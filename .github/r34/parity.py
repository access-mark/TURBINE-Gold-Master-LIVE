"""Re-use strict R27P2 capture protocol against the deployed R29P1 baseline.
Pricing and Founding 500 intentionally change and are reviewed in full render evidence.
"""
import importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("r27parity",ROOT/".github/r27/visual_parity.py")
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
v.BASE="cf6ce18dcd75da8473affcd289a69dc5c8d35222"
v.PAGES=["index.html","occupations.html","my-business.html","trial.html","experience.html","industry-05.html","journeys.html","why-turbine.html"]
if __name__=="__main__":v.main()
