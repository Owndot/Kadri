import os,sys,runpy
from playwright.sync_api import BrowserType
launch = BrowserType.launch
def run(b,**kwargs):
    kwargs['executable_path']=os.environ['KADRI_CHROMIUM']
    return launch(b,**kwargs)
BrowserType.launch=run
sys.argv.pop(0)
runpy.run_path(sys.argv[0],run_name='__main__')
