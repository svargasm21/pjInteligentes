import sys
sys.path.insert(0, r'E:\Backup\computer_science\Unal\GapWise\pjInteligentes\src')

from gapwise.app_servicio import analizar
from gapwise.nivel import EstimadorFijo
from gapwise.debilidades.diagnostico import _LLMFalsoDiagnostico

est = EstimadorFijo([0.1, 0.2, 0.5, 0.1, 0.05, 0.05])
llm = _LLMFalsoDiagnostico()

def analizar_texto(txt):
    if not txt:
        return 'No text provided'
    try:
        resultado = analizar(texto=txt, estimador=est, llm=llm, idioma='en')
        return f'Nivel: {resultado["nivel"]}'
    except Exception as e:
        return f'Error: {str(e)[:100]}'

import gradio as gr

demo = gr.Interface(
    fn=analizar_texto,
    inputs=gr.Textbox(label='Texto'),
    outputs=gr.Textbox(label='Resultado'),
    title='Gapwise Test',
    debug=False,
    inbrowser=False
)
print('Interface created successfully')
# Don't launch - just verify it creates
print('Would launch with: demo.launch(inbrowser=False, share=False)')