from pathlib import Path
import re
import matplotlib.text as mt
import matplotlib.pyplot as plt

def dimensions(fig, prior):
    pattern=rb'/MediaBox\s*\[([^\]]+)\]'
    box=re.search(pattern,prior.read_bytes()).group(1).split()
    w,h=fig.get_size_inches()*72
    assert len(box)==4 and all(abs(a-b)<1e-6 for a,b in zip(map(float,box),[0,0,w,h]))

def verify_plot(fig, name):
    fig.set_dpi(120)
    fig.canvas.draw()
    check_labels(fig)
    dimensions(fig,Path('../../baseline/logs/journal-either')/(name+'.pdf'))
    fig.savefig(name+'.png')

def check_labels(fig):
    for text in fig.findobj(mt.Text):
        if text.get_visible() and text.get_text():
            b=text.get_window_extent()
            if fig.bbox.overlaps(b): assert text.get_fontsize()>=12
