"""Virtual volunteers, many loads each: an event world with a mechanistic truth.

Each volunteer does eight two-minute exercise loads of different sizes, with recovery gaps of
different lengths, so that some loads start before the body has fully recovered. The size of each
load is scaled to the volunteer's lean mass, which keeps heart rate off its ceiling.

    rest 60 s, then 8 x (load 120 s, gap 90 to 240 s)

Usage (PYTHONPATH must point at a Pulse build; see README):
    python3 volunteers_events.py /path/to/pulse/install/bin out_dir [n=32] [workers=2]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from volunteers import SAMPLE_S, draw

N_LOADS, LOAD_S = 8, 120


def run(args):
    spec, root, out_dir = args
    path = os.path.join(out_dir, f"e{spec['id']:03d}.json")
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
    names = ["HeartRate", "SystolicArterialPressure", "DiastolicArterialPressure", "RespirationRate",
             "TotalPulmonaryVentilation", "OxygenSaturation", "CoreTemperature", "SkinTemperature",
             "CardiacOutput", "HeartStrokeVolume", "OxygenConsumptionRate", "TotalMetabolicRate", "FatigueLevel"]
    units = [FrequencyUnit.Per_min, PressureUnit.mmHg, PressureUnit.mmHg, FrequencyUnit.Per_min,
             VolumePerTimeUnit.L_Per_min, None, TemperatureUnit.C, TemperatureUnit.C,
             VolumePerTimeUnit.L_Per_min, VolumeUnit.mL, VolumePerTimeUnit.mL_Per_min, PowerUnit.W, None]
    mgr = SEDataRequestManager([SEDataRequest.create_physiology_request(n, unit=u) for n, u in zip(names, units)])
    pulse = PulseEngine(data_root_dir="./")
    pulse.log_to_console(False)
    pc = SEPatientConfiguration()
    pc.set_data_root_dir("./")
    p = pc.get_patient()
    p.set_name(f"e{spec['id']:03d}")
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
                "heart_rate_maximum"):
        s = getattr(init, "get_" + key)()
        body[key] = {"value": s.get_value(), "unit": str(s.get_unit())}
    rng = np.random.default_rng(1000 + spec["id"])
    base = 0.045 * body["lean_body_mass"]["value"] / 55.0          # load scaled to lean mass
    plan = [("rest", 60, 0.0)]
    for k in range(N_LOADS):
        plan.append((f"load{k}", LOAD_S, float(base * rng.uniform(0.4, 1.6))))
        plan.append((f"gap{k}", int(rng.integers(18, 49)) * SAMPLE_S, 0.0))
    rows, t = [], 0
    for phase, dur, intensity in plan:
        ex = SEExercise()
        ex.get_intensity().set_value(intensity)
        pulse.process_action(ex)
        for _ in range(dur // SAMPLE_S):
            if not pulse.advance_time_s(SAMPLE_S):
                return spec["id"], "failed during " + phase, time.time() - t0
            t += SAMPLE_S
            rows.append([t, phase, intensity] + [float(x) for x in pulse.pull_data()[1:]])
    json.dump({"spec": spec, "body": body, "plan": plan, "columns": ["t_s", "phase", "intensity"] + names,
               "rows": rows, "seconds": round(time.time() - t0, 1)}, open(path, "w"))
    return spec["id"], "ok", time.time() - t0


if __name__ == "__main__":
    root, out_dir = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 32
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    os.makedirs(out_dir, exist_ok=True)
    with Pool(workers, maxtasksperchild=1) as pool:
        for vid, status, secs in pool.imap_unordered(run, [(s, root, out_dir) for s in draw(n, seed=1)]):
            print(vid, status, round(secs), flush=True)
