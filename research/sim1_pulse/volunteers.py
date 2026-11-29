"""Virtual volunteers in the Pulse Physiology Engine: two standard exercise loads each.

Each volunteer is a healthy adult defined by sex, age, height, weight, body fat and resting
heart rate, blood pressure and breathing rate. Pulse works out the rest of the body from those.
Every volunteer then follows the same protocol while vitals are recorded every 5 seconds:

    rest 60 s, easy exercise 180 s, recover 300 s, harder exercise 180 s, recover 300 s

Usage (PYTHONPATH must point at a Pulse build; see README):
    python3 volunteers.py /path/to/pulse/install/bin out_dir [n=40] [workers=2]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

PROTOCOL = [("rest", 60, 0.0), ("easy", 180, 0.03), ("recover1", 300, 0.0),
            ("hard", 180, 0.07), ("recover2", 300, 0.0)]
SAMPLE_S = 5


def draw(n, seed=0):
    """Volunteers spread across the healthy ranges Pulse accepts."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        male = bool(rng.random() < 0.5)
        height = rng.uniform(165, 188) if male else rng.uniform(153, 174)
        bmi = rng.uniform(19, 29)
        sys_bp = rng.uniform(96, 119)
        out.append({"id": i, "male": male, "age_yr": float(rng.uniform(19, 64)), "height_cm": float(height),
                    "weight_kg": float(bmi * (height / 100) ** 2),
                    "fat_fraction": float(rng.uniform(0.06, 0.24) if male else rng.uniform(0.14, 0.31)),
                    "hr_rest": float(rng.uniform(61, 95)), "sys_rest": float(sys_bp),
                    "dia_rest": float(np.clip(sys_bp - rng.uniform(32, 46), 61, 79)),
                    "rr_rest": float(rng.uniform(10, 18))})
    return out


def run(args):
    spec, root, out_dir = args
    path = os.path.join(out_dir, f"v{spec['id']:03d}.json")
    if os.path.exists(path):
        return spec["id"], "cached", 0.0
    from pulse.cdm.engine import SEDataRequest, SEDataRequestManager
    from pulse.cdm.patient import SEPatient, SEPatientConfiguration, eSex
    from pulse.cdm.patient_actions import SEExercise
    from pulse.cdm.scalars import (FrequencyUnit, LengthUnit, MassUnit, PowerUnit, PressureUnit,
                                   TemperatureUnit, TimeUnit, VolumePerTimeUnit, VolumeUnit)
    from pulse.engine.PulseEngine import PulseEngine
    t0 = time.time()
    os.chdir(root)
    names = ["HeartRate", "SystolicArterialPressure", "DiastolicArterialPressure", "MeanArterialPressure",
             "RespirationRate", "TidalVolume", "TotalPulmonaryVentilation", "OxygenSaturation",
             "CoreTemperature", "SkinTemperature", "CardiacOutput", "HeartStrokeVolume",
             "OxygenConsumptionRate", "TotalMetabolicRate", "BloodVolume", "AchievedExerciseLevel", "FatigueLevel"]
    units = [FrequencyUnit.Per_min, PressureUnit.mmHg, PressureUnit.mmHg, PressureUnit.mmHg,
             FrequencyUnit.Per_min, VolumeUnit.mL, VolumePerTimeUnit.L_Per_min, None,
             TemperatureUnit.C, TemperatureUnit.C, VolumePerTimeUnit.L_Per_min, VolumeUnit.mL,
             VolumePerTimeUnit.mL_Per_min, PowerUnit.W, VolumeUnit.mL, None, None]
    mgr = SEDataRequestManager([SEDataRequest.create_physiology_request(n, unit=u) for n, u in zip(names, units)])
    pulse = PulseEngine(data_root_dir="./")
    pulse.log_to_console(False)
    pc = SEPatientConfiguration()
    pc.set_data_root_dir("./")
    p = pc.get_patient()
    p.set_name(f"v{spec['id']:03d}")
    p.set_sex(eSex.Male if spec["male"] else eSex.Female)
    p.get_age().set_value(spec["age_yr"], TimeUnit.yr)
    p.get_height().set_value(spec["height_cm"], LengthUnit.cm)
    p.get_weight().set_value(spec["weight_kg"], MassUnit.kg)
    p.get_body_fat_fraction().set_value(spec["fat_fraction"])
    p.get_heart_rate_baseline().set_value(spec["hr_rest"], FrequencyUnit.Per_min)
    p.get_systolic_arterial_pressure_baseline().set_value(spec["sys_rest"], PressureUnit.mmHg)
    p.get_diastolic_arterial_pressure_baseline().set_value(spec["dia_rest"], PressureUnit.mmHg)
    p.get_respiration_rate_baseline().set_value(spec["rr_rest"], FrequencyUnit.Per_min)
    if not pulse.initialize_engine(pc, mgr):
        return spec["id"], "failed to stabilise", time.time() - t0
    init = SEPatient()
    pulse.get_initial_patient(init)
    body = {}
    for key in ("basal_metabolic_rate", "blood_volume_baseline", "lean_body_mass", "total_lung_capacity",
                "heart_rate_maximum", "skin_surface_area", "tidal_volume_baseline", "vital_capacity"):
        s = getattr(init, "get_" + key)()
        body[key] = {"value": s.get_value(), "unit": str(s.get_unit())}
    t_stab = time.time() - t0
    rows, t = [], 0
    for phase, dur, intensity in PROTOCOL:
        ex = SEExercise()
        ex.get_intensity().set_value(intensity)
        pulse.process_action(ex)
        for _ in range(dur // SAMPLE_S):
            if not pulse.advance_time_s(SAMPLE_S):
                return spec["id"], "failed during " + phase, time.time() - t0
            t += SAMPLE_S
            rows.append([t, phase] + [float(x) for x in pulse.pull_data()[1:]])
    json.dump({"spec": spec, "body": body, "columns": ["t_s", "phase"] + names, "rows": rows,
               "seconds": {"stabilise": round(t_stab, 1), "total": round(time.time() - t0, 1)}}, open(path, "w"))
    return spec["id"], "ok", time.time() - t0


if __name__ == "__main__":
    root, out_dir = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    os.makedirs(out_dir, exist_ok=True)
    with Pool(workers, maxtasksperchild=1) as pool:
        for vid, status, secs in pool.imap_unordered(run, [(s, root, out_dir) for s in draw(n)]):
            print(vid, status, round(secs), flush=True)
