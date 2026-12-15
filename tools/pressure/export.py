"""find.pt, fine.pt, read.pt -> the app's models/gauge_*.onnx, checking both give the same."""
import sys
from pathlib import Path
import numpy as np, onnxruntime as ort, torch
from train_find import Finder, HERE
from train_read import Reader
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
for name, net, shape in (("find", Finder(3), (1, 3, 320, 320)), ("fine", Finder(1), (1, 1, 256, 256)), ("read", Reader(), (1, 1, 96, 496))):
    net.load_state_dict(torch.load(HERE / f"{name}.pt")); net.eval()
    x = torch.randn(*shape); f = OUT / f"gauge_{name}.onnx"
    torch.onnx.export(net, (x,), str(f), input_names=["x"], output_names=["y"], opset_version=17, dynamo=False)
    y = ort.InferenceSession(str(f), providers=["CPUExecutionProvider"]).run(None, {"x": x.numpy()})[0]
    print(f.name, f"{f.stat().st_size / 1e6:.1f} MB", "largest difference", float(np.abs(y - net(x).detach().numpy()).max()))
