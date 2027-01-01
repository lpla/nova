# GX80 1.3 · Devolución de pantalla y recuperación de la webcam

[English](restoration.md) · [Guía del fork](README.es.md) · [Mediciones físicas anteriores](ram.es.md) · [Pruebas ARM](../../developer/host/test_restore_payload.py)

**Estado experimental.** Se han comprobado las funciones de NOVA con periféricos simulados. Falta validar en una cámara la versión que incorpora estos cambios. Todavía no se ha completado una tanda de tres minutos por USB.

## Qué se ha corregido

1. **Cierre del menú.** En la [PR #47 de Andrea Faggin](https://github.com/frxncyyy/nova/pull/47), integrada en [b1d7d0e](https://github.com/lpla/nova/commit/b1d7d0e), se protege la devolución de la pantalla. Si la interfaz completa la entrega mientras la tarea de NOVA espera, el búfer deja de pertenecer a NOVA. Se omiten el segundo borrado y el doble recuento. Si nadie ha presentado un fotograma al cabo de 1.500 ms, la tarea todavía puede limpiar las 480 filas de su propio búfer.
2. **Salida de vídeo.** La [PR #48 del mismo autor](https://github.com/frxncyyy/nova/pull/48), integrada en [2cd430b](https://github.com/lpla/nova/commit/2cd430b), conserva la información necesaria para retirar la pantalla virtual y el formato 1080p al detener la webcam. En la tercera etapa de recuperación, NOVA solo vuelve a aplicar el cambio que la cámara ya había deshecho. Al parar respeta cambios ajenos.
3. **Reinicio del codificador.** Durante la pausa deliberada de 300 ms de la segunda etapa, la comprobación ordinaria podía interpretar que el codificador se había parado por accidente. El [cambio del fork](https://github.com/lpla/nova/commit/df9cc3b) deja el reinicio en manos de la recuperación. Si el motor tarda en responder, el siguiente intento ordinario respeta los dos segundos de espera existentes. Una parada inesperada fuera de la pausa sigue teniendo recuperación.

## Cómo repetir la prueba sin cámara

Desde `developer/`, prepara el [entorno de 1.3](README.es.md#compilar-para-firmware-13) y descarga una vez los seis archivos fijados mediante `fetch`. Usa nombres nuevos para los directorios si ya existen. El compilador trabaja con el último commit. Tras instalar las dependencias, la compilación y el ensayo funcionan sin red.

```sh
python3 -m pip install --only-binary=:all: -r requirements-arm.txt -r requirements-fw13.txt
python3 -I tools/port13/gx80_lab.py build restore-normal
python3 -I tools/port13/gx80_lab.py build restore-ram --ram
python3 host/test_restore_payload.py out/gx80-fw13/restore-normal
python3 host/test_restore_payload.py out/gx80-fw13/restore-ram
python3 host/test_ram_payload.py out/gx80-fw13/restore-ram
```

Cada ejecución de `test_restore_payload.py` usa un directorio con `payload.arm`, `payload.sym` y `report.json` de la misma compilación. [La máquina virtual](../../developer/host/payload_vm.py) verifica la huella de la imagen y comprueba el retorno y la pila de cada llamada. El archivo de símbolos queda en el ordenador. Estas pruebas no requieren conectar el USB ni arrancan el firmware de Panasonic.

- **Dos pruebas de pantalla.** El reloj simulado avanza hasta justo antes del vencimiento y después hasta el límite. En una ejecución se intercala la función real `disp_swap_post` durante la espera de `disp_poll`. En la otra vence el tiempo sin intervención de la interfaz. Se cuentan los borrados, las limpiezas de caché, la invalidación del indicador y las devoluciones.
- **Doce pruebas de webcam.** El controlador de NOVA recibe una devolución de llamada con datos sintéticos. Se deja de entregar vídeo para activar el detector de bloqueo. Se controlan los tiempos del codificador, el estado intermedio de parada a los 149 ms y el reposo a los 150 ms. El ensayo cubre una parada normal, una nueva sesión, las cuatro combinaciones de restauración previa, cambios ajenos y respuesta tardía.
- **Monitor de RAM.** En el perfil de diagnóstico se repiten además las ocho fases de color. La prueba de webcam comprueba que ese perfil evita escribir el registro de bloqueo. La escritura del perfil normal se intercepta en el emulador.

El ensayo controla el tiempo y los estados de los periféricos. Quedan fuera el controlador USB del Mac, la respuesta eléctrica del puerto, los tiempos reales de la GPU, la planificación entre núcleos y los JPEG del sensor.

## Resultados de regresión

Se ejecutaron los mismos 14 casos sobre cada componente enlazado en el Mac. La primera fila usa el código de partida con un mapa de símbolos para el emulador. Cada fila incluye los cambios de las anteriores.

| Código | Normal | Monitor de RAM |
| --- | ---: | ---: |
| `c1354f6` | 5/14 | 5/14 |
| + #47 | 6/14 | 6/14 |
| + #48 | 11/14 | 11/14 |
| + corrección del reinicio | 14/14 | 14/14 |

La [corrección independiente](https://github.com/lpla/nova/tree/fix/webcam-encoder-restart) incluye cuatro pruebas ARM para la base original con este único cambio. Requiere LLVM, LLD y Unicorn. Consulta las [ramas independientes](README.es.md#correcciones-y-contribuciones).

## Qué queda por probar en una GX80

1. Con la batería cargada, empieza sin USB ni HDMI. Comprueba apertura y cierre de NOVA, media pulsación, reproducción, vuelta al directo y una fotografía RAW+JPEG. Hazlo antes de usar la webcam.
2. En un ensayo aparte, usa un cable directo y el monitor de diagnóstico en reposo. Empieza sin película ni LUT. Comprueba que se recibe vídeo y que la cámara confirma el final. Registra por separado saltos de secuencia, errores de transporte y contadores de memoria.
3. Comprueba de nuevo el visor, la pantalla, la reproducción y el disparo. Si la conexión y la parada son normales, repite después con una película, una LUT y ambas. Detente ante un aviso o falta de respuesta. Evita forzar una desconexión o un bloqueo del codificador en la cámara.

Los dos incidentes [observados con la versión anterior](ram.es.md) tuvieron finales distintos. No hay constancia de que la cámara alcanzara esas etapas de recuperación. La causa del primer corte USB sigue abierta.
