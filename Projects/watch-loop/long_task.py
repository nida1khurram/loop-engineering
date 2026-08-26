import time
import os

print("Long task starting...")
time.sleep(30)  # 30 seconds ka kaam

# Task complete - ek file banayein
with open("task_complete.txt", "w") as f:
    f.write("Task completed at: " + str(time.time()))
    
print("Task finished!")