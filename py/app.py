import sys
import subprocess
import os

# Install required packages from requirements.txt
def install_requirements():
    """Install packages from requirements.txt if it exists"""
    requirements_file = os.path.join(os.path.dirname(__file__), 'requirements.txt')
    
    if os.path.exists(requirements_file):
        try:
            print("Checking and installing required packages...")
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', requirements_file, '--quiet'])
            print("All required packages are installed.\n")
        except subprocess.CalledProcessError as e:
            print(f"Warning: Failed to install some packages: {e}")
            print("Continuing anyway...\n")

# Install requirements before importing other modules
install_requirements()

import util


if __name__ == "__main__":
    # Handle command line: python app.py cuid=AB73969
    cmd_cuid = next((arg.split('=')[1] for arg in sys.argv if arg.startswith("cuid=")), None)

    if cmd_cuid is None:
        cmd_cuid = util.loadConfig.DEFAULT_CUID
    print(f"Using CUID: {cmd_cuid}")
    cuids =',' .join(util.getEmaillist(cmd_cuid).values())
    util.getChangeRequests(cuids, triggering_cuid=cmd_cuid)
    # util.getIncidents()

    # util.getTasks()
    