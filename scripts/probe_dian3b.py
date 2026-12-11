import os, runpy, sys
sys.argv = ["x", "Basesestadisticasexportaciones/01_Exportaciones_2005_Enero.zip", "Basesestadisticasimportaciones/01_Importaciones_2005_Enero.zip", "Basesestadisticasexportaciones/01_Exportaciones_2015_Enero.zip"]
runpy.run_path("probe_dian3.py", run_name="__main__")
