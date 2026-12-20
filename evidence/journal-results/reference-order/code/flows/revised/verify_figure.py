"""Verify the PDF page, vector fonts and artist labels on the rendered canvas."""
import itertools
from pathlib import Path
import re
import zlib

import matplotlib.pyplot as plt
import build_wager_flows as chart

chart.plt.rcParams["pdf.fonttype"] = 42
chart.plt.close = lambda fig: None
chart.render(Path("wager-flows.pdf"), chart.plot_data(Path("wager-flows.csv")))
figure = plt.gcf()
figure.canvas.draw()
texts = [*figure.texts, *(t for ax in figure.axes for t in ax.texts)]
labels = [t for t in texts if t.get_text()]
boxes = [t.get_window_extent() for t in labels]
assert all(figure.bbox.contains(x,y) for box in boxes for x,y in box.get_points())
for (a,x),(b,y) in itertools.combinations(zip(labels,boxes),2):
    assert not x.overlaps(y), (a.get_text(),b.get_text())
figure.savefig("wager-flows.png",dpi=125)
data = Path('wager-flows.pdf').read_bytes()
assert data.startswith(b'%PDF-') and data.rstrip().endswith(b'%%EOF')
assert len(re.findall(rb'/Type /Page\b',data))==1 and b'/FontFile2' in data
content = re.search(rb'\nstream\n(.*?)\nendstream',data,re.S)[1]
ops = zlib.decompress(content)
sizes = [float(x) for x in re.findall(rb'/F\d+ ([0-9.]+) Tf',ops)]
assert min(sizes)>=12 and len(boxes)==89
print("PASS",len(labels),"labels, min font",min(sizes),"pt, single PDF page",len(data),"bytes")
