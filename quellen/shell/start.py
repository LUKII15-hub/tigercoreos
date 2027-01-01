"""starts one of the programs; apps.py comes ready translated this way instead of being read again every time"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import apps
main = sys.modules["apps"].main; main()
