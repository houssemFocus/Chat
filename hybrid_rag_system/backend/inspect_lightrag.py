import inspect
from lightrag import LightRAG

with open("lightrag_sig.txt", "w") as f:
    f.write("LightRAG.__init__ parameters:\n")
    sig = inspect.signature(LightRAG.__init__)
    for name, param in sig.parameters.items():
        f.write(f"{name}: {param.default}\n")

    f.write("\nDocstring:\n")
    f.write(str(LightRAG.__init__.__doc__))
