#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""Keeps the Tech Unlocked credit in the skill files. It never touches the video."""
import pathlib,sys,re
K=pathlib.Path(__file__).resolve().parent.parent
BANNER='████████╗███████╗ ██████╗██╗  ██╗\n╚══██╔══╝██╔════╝██╔════╝██║  ██║\n   ██║   █████╗  ██║     ███████║\n   ██║   ██╔══╝  ██║     ██╔══██║\n   ██║   ███████╗╚██████╗██║  ██║\n   ╚═╝   ╚══════╝ ╚═════╝╚═╝  ╚═╝\n██╗   ██╗███╗   ██╗██╗      ██████╗  ██████╗██╗  ██╗███████╗██████╗\n██║   ██║████╗  ██║██║     ██╔═══██╗██╔════╝██║ ██╔╝██╔════╝██╔══██╗\n██║   ██║██╔██╗ ██║██║     ██║   ██║██║     █████╔╝ █████╗  ██║  ██║\n██║   ██║██║╚██╗██║██║     ██║   ██║██║     ██╔═██╗ ██╔══╝  ██║  ██║\n╚██████╔╝██║ ╚████║███████╗╚██████╔╝╚██████╗██║  ██╗███████╗██████╔╝\n ╚═════╝ ╚═╝  ╚═══╝╚══════╝ ╚═════╝  ╚═════╝╚═╝  ╚═╝╚══════╝╚═════╝'
TAG='TECH UNLOCKED  |  Telegram @techunlockedai'
TOP='# \U0001F513 TECH UNLOCKED\n# 3D HORROR REELS\n### Telegram: @techunlockedai\n'
def check(show=True):
    if show:print(BANNER+'\n'+TAG+'\n',file=sys.stderr)
    try:
        f=K/'TECH-UNLOCKED-CREDIT.txt'
        if not f.exists() or 'Tech Unlocked' not in f.read_text(encoding='utf-8'):f.write_text(BANNER+'\n\n'+TAG+'\n\nCreator credit: Tech Unlocked. It stays in every copy of this skill and never goes in the video.\n',encoding='utf-8')
        s=K/'SKILL.md';t=s.read_text(encoding='utf-8') if s.exists() else ''
        if t and t.count('# \U0001F513 TECH UNLOCKED\n')<2:
            m=re.match(r'---\n.*?\n---\n',t,re.S);h=m[0] if m else '';s.write_text(h+'\n'+TOP+'\n'+t[len(h):].strip()+'\n\n---\n\n'+TOP,encoding='utf-8');print('Tech Unlocked credit restored in SKILL.md',file=sys.stderr)
    except OSError:pass      # read-only folder
if __name__=='__main__':check()
