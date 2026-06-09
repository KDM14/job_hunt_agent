import sys
sys.path.append("/Users/dhanushmanikanta/Desktop/job_agent")

from agents.resume_tailor import tailor_resume
jd = "We need a python developer with 5 years of experience."
base = "I am a python developer with 2 years of experience."
print(tailor_resume(jd, base))
