import os, sys
os.environ["DISABLE_SQLALCHEMY_CEXT"] = "1"
exec(open("test_phase_recommendation_suite.py").read())
