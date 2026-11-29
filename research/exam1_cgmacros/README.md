# Exam 1: CGMacros action exam

Does knowing the action (a logged meal) help predict the body's response (glucose rise)? Shared or personal model? What is each data source worth?

Data is **not** in this repository. Download CGMacros v1.0.0 from PhysioNet (https://physionet.org/content/cgmacros/1.0.0, licence CC BY-NC-SA 4.0, research use only), unzip without the photos, and pass the `CGMacros` folder:

```bash
pip install numpy pandas scikit-learn
python3 -I exam1_cgmacros.py /path/to/CGMacros results.json   # about 15 seconds
```

`results.json` holds the numbers from the first run (29 November 2026). The write-up is in [`docs/WORLD_MODEL_DESIGN_V0.md`](../../docs/WORLD_MODEL_DESIGN_V0.md).

Cite the dataset: Gutierrez-Osuna, Kerr, Mortazavi, Das. CGMacros: a scientific dataset for personalized nutrition and diet monitoring (v1.0.0). PhysioNet, 2025. https://doi.org/10.13026/3z8q-x658
