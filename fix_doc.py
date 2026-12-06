import os
os.chdir(r'E:\Backup\computer_science\Unal\GapWise\pjInteligentes')
with open('DOCUMENTACION_PROYECTO.md', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Line 376 (index 375) - replace the Entrada line
old_target = '- **Entrada:** nivel, debilidades (por ahora sacadas de los errores anotados por humanos en FCE) y frases reales del estudiante.'
new_line = '- **Entrada:** nivel, debilidades (provenientes del **diagnóstico gramatical LLM + ERRANT** sobre el texto del estudiante, o desde las anotaciones de FCE si no está disponible) y frases reales del estudiante.'

if lines[375].strip() == old_target:
    lines[375] = new_line + '\n'
    print('Line 376 replaced successfully')
else:
    print('Line 375 did not match')
    print(f'Expected: {repr(old_target)}')
    print(f'Got: {repr(lines[375].strip())}')

# Replace the "Estado" section
old_estado = '- **Estado:** código y 100+ pruebas con un LLM falso. No hay todavía una corrida medida en GPU (calidad de los\nejercicios, tiempo por práctica). La revisión humana de 100 ejercicios que pide la propuesta está pendiente.'
new_estado = '- **Estado:** código y 100+ pruebas con un LLM falso. No hay todavía una corrida medida en GPU (calidad de los\nejercicios, tiempo por práctica). La revisión humana de 100 ejercicios que pide la propuesta está pendiente. El diagnóstico (módulo `src/gapwise/debilidades/diagnostico.py`) puede prover las debilidades automáticamente cuando está disponible, integrándose con el generador de ejercicios.'

# Find and replace the old_estado
for i, line in enumerate(lines):
    if 'código y 100+ pruebas' in line and 'LLM falso' in line:
        # Also check the next line starts with "No hay"
        if i + 1 < len(lines) and 'No hay' in lines[i + 1]:
            lines[i] = new_estado + '\n'
            print(f'Line {i+1} replaced')
            break

# Write back
with open('DOCUMENTACION_PROYECTO.md', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('Document updated complete')