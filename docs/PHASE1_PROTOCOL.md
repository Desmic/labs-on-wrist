# Phase 1 protocol: the personal health observatory

29 November 2026 · Desmic (Kumar Shashank) · Labs on the Wrist research

> Research protocol draft. Not a medical device, not medical advice, and not yet reviewed by an ethics committee. No participant data is stored in this repository.
>
> Live version with comments: [Claude doc](https://claude.ai/artifact/L6p1ng7XTVQwyoXojBwUNc)

Phase 1 over-measures a few consenting adults for 12 weeks with consumer devices, open hardware and a phone, calibrates them against medical-grade equipment, and lets the data decide two things: what the holistic model is made of, and what hardware is worth building.

## At a glance

```mermaid
flowchart LR
  M["12 weeks, 4 to 9 adults<br/>Watches, arm sensor, ring<br/>Home reference devices<br/>Daily five-minute protocol<br/>Weekly function battery<br/>Life log and event button<br/>Clinic calibration days"]
  M --> A[Agreement map<br/>vs medical-grade reference] --> A2[Calibration functions<br/>per device and context]
  M --> R[Repeatability map<br/>can it detect real change?] --> R2[Personal baseline set<br/>measures worth tracking]
  M --> D[Redundancy map<br/>which streams are spare?] --> D2[Model constituents<br/>axes the data proposes]
  M --> C[Cost frontier<br/>cheapest rung per axis] --> C2[Hardware to build<br/>gaps no device fills]
```

All the measurement layers feed each map. The last two decisions are the ones the project has left open on purpose: what the holistic model is made of, and what hardware to build.

## Who takes part and ground rules

Four to nine consenting adults take part, every measurement is non-invasive, and nothing in the study gives medical advice or changes treatment.

- **Participants:** the team and adult volunteers. People with epilepsy join if they choose, as co-designers as well as participants.
- **Consent:** written, with a separate yes or no for each data stream. Anyone can pause, withdraw or ask for deletion at any time.
- **Research, not care:** every participant keeps following their own doctor's plan.
- **Skipping is normal:** any step can be skipped on any day, and a skipped step is logged, not chased.
- **Stop rule:** a test ends at once on dizziness, chest pain, unusual breathlessness or an aura.
- **Ethics:** confirm the approval route with the doctors' institution before enrolling anyone outside the founding team, and before publishing.

Extra rules for participants with epilepsy:

- Their own neurologist clears the challenge tests before the first one.
- No hyperventilation or deep paced breathing, no breath-holding, no sleep restriction and no flashing-light tasks.
- The step test is done with another person present.

## Device matrix

The kit mixes three kinds of device on the same body: consumer devices, open hardware we can modify, and home reference devices. Prices and availability in India are not checked yet; get quotes before ordering.

| Rung | Device | What it gives | Access | Role |
| --- | --- | --- | --- | --- |
| Phone | Any Android phone | Camera pulse from a fingertip, motion, voice, tapping, check-ins | Full, through our own app or form | The instrument almost everyone already has |
| Watch A | Samsung Galaxy Watch 4 or later | Raw PPG (green, red, infrared) and accelerometer at 25 Hz, skin temperature, beat intervals | [Samsung Health Sensor SDK](https://developer.samsung.com/health/sensor/guide/data-specifications.html); distribution needs partner approval | Raw-signal test bench |
| Watch B | A budget watch common in India | Heart rate, steps and sleep summaries | To test through [Gadgetbridge](https://gadgetbridge.org/) or Health Connect | Shows what the cheapest watch rung can give |
| Arm | [Polar Verity Sense](https://github.com/polarofficial/polar-ble-sdk) | Raw PPG and accelerometer, recorded to its own memory | Polar BLE SDK, open source | Second optical site and a candidate form factor |
| Open hardware | [ProtoCentral HealthyPi Move](https://protocentral.com/product/healthypi-move/) | ECG, wrist and finger PPG, skin conductance, temperature, motion | Open firmware and hardware files | Starting point for our own hardware |
| Ring (optional) | [Ultrahuman Ring AIR](https://www.ultrahuman.com/blog/accessing-the-ultrahuman-partnership-api/) | PPG, temperature, motion | Developer programme, by application | Night-time comfort comparison |
| Reference | Polar H10 chest strap | ECG at 130 Hz and beat-to-beat intervals | Polar BLE SDK | Heart reference at home |
| Reference | Validated upper-arm blood-pressure cuff | Blood pressure | Manual entry or Bluetooth | Daily blood pressure |
| Reference | Fingertip pulse oximeter, thermometer, scale | Oxygen saturation, temperature, weight | Manual entry | Daily basics |
| Function | Hand dynamometer, a step, a stopwatch | Grip strength, step-test recovery, sit-to-stand count | Manual entry | Weekly function battery |

Two participants wear every device, so devices can be compared on the same body. The others wear a subset: phone, one watch and the home reference devices.

## Schedule

The active burden is about six minutes a day and fifteen minutes a week; everything else is passive wear.

| When | What | Active time |
| --- | --- | --- |
| All day and night | Watches worn; phone sensing for the streams each person switched on | None |
| Nights, and during exercise | Arm sensor | None |
| One night a week | Chest strap worn overnight | None |
| Every morning | The daily protocol below | About 5 minutes |
| Every evening | Check-in: sleep, stress, illness, medication taken, anything unusual | 1 minute |
| Once a week | Function battery | About 15 minutes |
| As it happens | Event button or log entry: illness, travel, fasting day, bad night, medication change, seizure or aura | Seconds |
| Weeks 2, 8 and 14 | Clinic calibration day | Half a day |

## Daily five-minute protocol

The morning protocol captures how the body responds to a small standard load, at the same time each day, before food or caffeine.

1. Put on the chest strap and lie still for 2 minutes. This gives resting heart rate and beat-to-beat variability on every device at once.
2. Stand up and stay standing for 1 minute. The heart-rate rise and settling is the first response measure.
3. Sit down. Rest a fingertip on the phone camera for 30 seconds for the camera pulse.
4. Take one blood-pressure reading, then oximeter, temperature and weight.
5. Do the phone tasks: 30 seconds of tapping, 30 seconds of reaction time, and one fixed sentence read aloud. Voice is scored on the phone and the audio is not kept.
6. Answer four questions: sleep, energy, mood, anything unusual.

Weekly function battery, same day and time each week:

1. Grip strength, three tries per hand.
2. Sit-to-stand count in 30 seconds.
3. Three-minute step test, then 2 minutes seated to record heart-rate recovery.
4. Single-leg balance, 30 seconds per leg.
5. One minute of normal walking with the phone in a pocket.

## Clinic calibration days

On three days, every device records at the same moment as medical-grade equipment, so each consumer signal gets a measured error and a correction. The equipment list is a proposal to confirm with the doctors.

| Consumer signal | Reference (to confirm) | What we compute |
| --- | --- | --- |
| Pulse rate and beat intervals from watch, arm, ring and phone camera | Clinical ECG | Bias and limits of agreement at rest, after standing, and after light exercise |
| Oxygen saturation | Clinical pulse oximeter | Bias |
| Home cuff blood pressure | Staff-measured blood pressure | Bias and repeatability |
| Skin temperature | Clinical thermometer | Offset and drift across the three days |
| Breathing rate estimated from pulse signals | Respiratory belt or capnography | Bias at rest |
| Grip and function tests | Clinic dynamometer and observed tests | Agreement with home results |
| Sleep and wake timing | One night of polysomnography, if a sleep lab is available | Agreement on sleep and wake |
| Brain activity | EEG only when the participant's own doctor has already ordered one | Wearables recorded alongside, with permission |

Each session runs the same three blocks: 10 minutes resting, a posture change, and 5 minutes of light exercise. We also record skin tone on the Fitzpatrick scale, wrist size, age and sex, because optical sensors can behave differently across them.

## Data handling

Every stream lands in one time-aligned record per person, raw where the device allows, with events logged as carefully as signals.

- **One clock:** phone time is the reference. Each session starts with three firm taps of the device-wearing hand on a table, which shows up in every accelerometer and aligns the devices.
- **Raw first:** keep raw waveforms wherever a device gives them and summaries otherwise. Nothing is overwritten.
- **One record shape:** each observation carries a person code, device, body site, start and end time, sampling rate, unit and a quality flag. It also carries a trust tier: clinician-confirmed, medical-grade instrument, calibrated consumer device, uncalibrated device, self-report or model estimate.
- **Events are data:** meals, sleep, illness, medication timing, challenge tests and travel are timestamped events. A later model has to know what happened to the body, not only what the body showed.
- **Missing is recorded:** non-wear, skipped steps and dead batteries are logged, so gaps are known gaps.
- **Identity kept apart:** people appear as codes. The key linking codes to names stays offline with one person.
- **Storage:** encrypted, on storage the team controls. No participant data goes into the public repository or into third-party AI services.
- **Tools to start with:** [Wearipedia](https://github.com/Stanford-Health/wearipedia/) for consumer-wearable exports, the Polar BLE SDK, the HealthyPi open firmware, and a simple form for the daily protocol.

## Analysis plan

The data is turned into four maps, and each map makes one decision. Thresholds for every decision are written down before the data is opened.

| Map | Question | Method | Decision it makes |
| --- | --- | --- | --- |
| Agreement | How far is each consumer signal from its reference, and in which context? | Bland-Altman bias and limits of agreement, split by rest, sleep, motion and skin tone | A calibration function per device, and the contexts where a device is unusable |
| Repeatability | Can this measure detect a real change in one person? | Test-retest reliability, day-to-day variation within a person, minimal detectable change | Which measures enter the personal baseline |
| Redundancy | Which streams can be rebuilt from the others, and how many independent axes remain? | Leave-one-stream-out prediction; factor analysis at several timescales | The data's proposal for what the holistic model is made of; streams to drop |
| Cost frontier | What is the cheapest rung that tracks each axis? | Error against device cost and daily burden, shown as a curve | The specification for our own hardware and the minimal daily protocol |

Rules that keep a small dataset honest:

- Split by time blocks and by person, never by neighbouring samples.
- Report null results and unstable picks alongside the positive ones.
- A few people measured densely show structure within a person, not differences between people.
- Between-person structure comes from open cohorts and open models, run in parallel: [NHANES 2011-2014](https://www.physionet.org/content/minute-level-step-count-nhanes/1.0.2/) wrist motion with lab tests, and the open [PaPaGei](https://github.com/Nokia-Bell-Labs/papagei-foundation-model) PPG model.
- The axes the data proposes are named afterwards, with the doctors.

## Timeline

Setup takes two weeks, collection twelve, and the decision memo two more. These are planning estimates, and the clinic days depend on the doctors' calendar.

| Weeks | What happens | Done when |
| --- | --- | --- |
| 0 to 2 | Order devices, set up logging, sign consents, dry-run the daily protocol on the team | Three days of clean, time-aligned data from one person |
| 2 | First clinic calibration day; collection starts | Every device recorded against its reference once |
| 2 to 8 | Daily and weekly collection | At least 80% of mornings logged per person |
| 8 | Second clinic day; interim look at agreement and repeatability only | Devices that are unusable are dropped or replaced |
| 8 to 14 | Collection continues | Same |
| 14 | Third clinic day; collection ends | Drift across three clinic days measured |
| 14 to 16 | The four maps and a decision memo | A go or no-go on each device, and a first hardware specification |

## Open questions

- [ ] Which devices does the team already own?
- [ ] Which reference equipment can the doctors offer on a clinic day?
- [ ] Which ethics route applies before enrolling people outside the team?
- [ ] How many participants, and which two wear the full kit?
- [ ] Is Android-only acceptable for Phase 1?
- [ ] What is the device budget ceiling?
- [ ] What are the decision thresholds for each map? They must be set before the data is opened.

## Sources

Checked on 29 November 2026. Device capabilities change, so re-check before ordering.

- [Samsung Health Sensor SDK: data specifications](https://developer.samsung.com/health/sensor/guide/data-specifications.html)
- [Polar BLE SDK](https://github.com/polarofficial/polar-ble-sdk), covering the H10 and Verity Sense
- [HealthyPi Move product page](https://protocentral.com/product/healthypi-move/) and [hardware files](https://github.com/Protocentral/healthypi-move-hw)
- [Ultrahuman partner API and developer programme](https://www.ultrahuman.com/blog/accessing-the-ultrahuman-partnership-api/)
- [Gadgetbridge](https://gadgetbridge.org/)
- [Wearipedia, Stanford](https://github.com/Stanford-Health/wearipedia/)
- [PaPaGei open PPG foundation model](https://github.com/Nokia-Bell-Labs/papagei-foundation-model)
- [NHANES 2011-2014 wrist accelerometry on PhysioNet](https://www.physionet.org/content/minute-level-step-count-nhanes/1.0.2/)
- [Grip strength and mortality in 17 countries, the PURE study (Lancet, 2015)](https://pubmed.ncbi.nlm.nih.gov/25982160)
- [Smartphone camera pulse as a diabetes biomarker (Nature Medicine, 2020)](https://link.springer.com/article/10.1038/s41591-020-1010-5)
- [Day-to-day resting heart rate within individuals, 92,457 adults (PLOS ONE, 2020)](https://pmc.ncbi.nlm.nih.gov/articles/PMC7001906)
