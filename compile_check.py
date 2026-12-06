import py_compile
try:
    py_compile.compile("E:\Backup\computer_science\Unal\GapWise\pjInteligentes\src\gapwise\app.py", doraise=True)
    print("app.py compiles OK")
except py_compile.PyCompileError as e:
    print("Compilation error:", e)
