import sys
sys.path.insert(0, r'E:\Backup\computer_science\Unal\GapWise\pjInteligentes\src')

import gradio as gr
from gapwise.app_servicio import analizar
from gapwise.nivel import EstimadorFijo
from gapwise.debilidades.diagnostico import _LLMFalsoDiagnostico

est = EstimadorFijo([0.1, 0.2, 0.5, 0.1, 0.05, 0.05])
llm = _LLMFalsoDiagnostico()

def analyze(txt):
    if not txt:
        return 'No text provided'
    try:
        r = analizar(texto=txt, estimador=est, llm=llm, idioma='en')
        return f'Nivel: {r["nivel"]}'
    except Exception as e:
        return f'Error: {str(e)[:80]}'

# Simple Gradio interface
demo = gr.Interface(
    fn=analyze,
    inputs='text',
    outputs='text',
    title='Gapwise - Diagnóstico Gramatical',
    description='Ingrese un texto en inglés para estimar su nivel MCER y detectar debilidades gramaticales',
    examples=[
        ['I have seen him yesterday.'],
        ['She don\'t like it.'],
        ['I like apples.'],
    ],
    debug=False,
    inbrowser=False
)

print('Interface created successfully')
print('Launching Gradio app...')
print('The app will open in your default browser if inbrowser=True')
demo.launch(server_name='127.0.0.1', share=False, debug=False)