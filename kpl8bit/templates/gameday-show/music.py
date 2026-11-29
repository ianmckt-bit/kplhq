"""Music bed for this video: the shared N64 gritty beat (tools/music_n64.py) arranged by data['music']. usage: python3 -I music.py data.json out.wav"""
import os, runpy, sys
sys.argv = [sys.argv[0]] + sys.argv[1:]; runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'music_n64.py'), run_name='__main__')
