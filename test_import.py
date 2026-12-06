import sys
sys.path.insert(0, r'E:\Backup\computer_science\Unal\GapWise\pjInteligentes\src')
try:
    import gradio
    print('gradio ok', gradio.__version__)
except ModuleNotFoundError:
    print('gradio not installed')

try:
    from src.gapwise.app import lanzar_aplicacion
    print('lanzar_aplicacion import ok')
except Exception as e:
    print('error importing lanzar_aplicacion:', e)

try:
    from src.gapwise.app_servicio import analizar, crear_practica, calificar_respuesta
    print('app_servicio imports ok')
except Exception as e:
    print('error importing app_servicio:', e)
