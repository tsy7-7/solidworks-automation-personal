"""Python library packaging only; no post-install client configuration."""
from setuptools import setup
setup(name="solidworks-automation",version="1.2.0+local.20261021",
      description="Local optimized SolidWorks automation share edition",
      author="SolidWorks Automation Skill Contributors",license="MIT",
      url="https://github.com/wzyn20051216/solidworks-automation-skill",
      packages=["solidworks_automation"],package_dir={"solidworks_automation":"scripts"},
      install_requires=["pywin32>=305","comtypes>=1.2.0"],python_requires=">=3.10")
