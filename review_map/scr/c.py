import os
os.environ.update(SV_ALLOWED_HOSTS="testserver",SV_OFFLINE="1",SV_NO_NOTICES="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",http_proxy="http://127.0.0.1:9",https_proxy="http://127.0.0.1:9",HTTPS_PROXY="http://127.0.0.1:9",HTTP_PROXY="http://127.0.0.1:9")
import sys,os,time
W=os.environ.get("WT",os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/wt")
sys.path.insert(0,W+"/backend"); os.chdir(W+"/backend")
import numpy as np
from app import basemap
