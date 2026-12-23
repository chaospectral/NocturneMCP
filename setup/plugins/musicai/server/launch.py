"""MusicAI launcher for the Claude Desktop extension.
Runs the installed MusicAI server (<MusicAI>\\servers\\musicai) inside its own virtual environment.
stdout is reserved for MCP frames; nothing is printed here."""
import os, runpy, sys
home = os.environ.get('MUSICAI_HOME', r'{{MUSICAI_HOME}}')
server_dir = os.path.join(home, 'servers', 'musicai')
sys.path.insert(0, server_dir)
os.chdir(server_dir)
runpy.run_path(os.path.join(server_dir, 'server.py'), run_name='__main__')
