# Simulation 1: virtual volunteers in Pulse

Forty virtual healthy adults each do the same two short exercise loads in the [Pulse Physiology Engine](https://pulse.kitware.com/), an open physiology simulator from Kitware. The question is what a standard load reveals about a person that resting values do not, with the truth known because the simulator sets it. The write-up is in [`docs/WORLD_MODEL_DESIGN_V0.md`](../../docs/WORLD_MODEL_DESIGN_V0.md).

This is a simulator. Links between body systems exist here only as its authors wrote them, and it accepts healthy adults only (age 18 to 65, resting heart rate 60 to 100, blood pressure up to 120/80). Results test the method, not human biology.

## Files

| File | What it does |
| --- | --- |
| `volunteers.py` | Draws the volunteers, runs the protocol in Pulse, writes one file per volunteer |
| `volunteers_events.py` | Eight loads per volunteer, scaled to lean mass, for the event harness. Started, not yet finished: 7 of 32 volunteers |
| `analyse.py` | Leave-one-volunteer-out analysis with wearable-level sensor noise |
| `results.json` | Aggregate results from the first run (29 November 2026) |

## Protocol

Rest 60 s, easy load 180 s (intensity 0.03), recover 300 s, harder load 180 s (intensity 0.07), recover 300 s. Vitals every 5 s. Intensity is Pulse's fraction of maximal work rate.

## Build Pulse

Pulse has no ready-made Python package. It builds from source in about 40 minutes on two cores.

```bash
pip install "cmake>=3.31" "pybind11>=3.0"          # plus a C++ compiler and a Java JDK
git clone --depth 1 --branch REL_4_4_0 https://gitlab.kitware.com/physiology/engine.git pulse-src
mkdir pulse-build && cd pulse-build
cmake -DCMAKE_BUILD_TYPE=Release -DPulse_PYTHON_API=ON -DPulse_JAVA_API=ON -DPulse_GEN_DATA=OFF \
      -DUSE_SYSTEM_pybind11=ON -Dpybind11_DIR=$(python3 -m pybind11 --cmakedir) \
      -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ../pulse-src
make -j2
# generate the patient and substance files (the long state-generation step is not needed)
cd install/bin
java -classpath "Pulse.jar:$(ls ../../../pulse-src/src/java/jar/*.jar | tr '\n' ':')" com.kitware.pulse.dataset.DataSetReader
```

`USE_SYSTEM_pybind11` is only needed where GitHub source archives cannot be downloaded.

## Run

```bash
export PYTHONPATH=/path/to/pulse-build/install/bin:/path/to/pulse-build/install/python
python3 volunteers.py /path/to/pulse-build/install/bin volunteers 40 2     # about 2 minutes per volunteer per core
python3 -I analyse.py volunteers results.json
```
