# Tiempos de grano en la GX80 1.3

[English](grain-timing.md) · [Pruebas de disparo](shooting.es.md) · [Monitor de RAM](ram.es.md) · [Volver a la guía](README.es.md)

**Herramientas → Tiempos de grano** conserva en memoria los últimos 16 pases completos del procesado de Lumix, con el más reciente arriba. Está disponible en el perfil opcional `--ram`. Se consulta sin USB. **Una fila mide un pase de procesado.** Para saber cuántos corresponden a una foto, empieza con un disparo aislado.

![Historial simulado en ARM con tamaño por pase](grain-timing.png)

*La captura del emulador usa tiempos y tamaños de prueba. Las medidas físicas se detallan más abajo.*

## Al volver a encender

NOVA guarda la selección y deja el grano de foto inactivo al arrancar. La [versión revisada](https://github.com/lpla/nova/commit/671c6ee3810a8f82ea0e08d85839089451a43ba8) muestra **Inactivo (SET)** en **Ajuste fino → Grano (fotos)** cuando hay un nivel efectivo pendiente. Pulsa SET para abrir el selector. Comprueba el nivel resaltado y pulsa SET otra vez para activarlo. Abrir y volver con Fn2 conserva el estado inactivo. Si el nivel efectivo es Off, no se pide confirmación. La elección se vuelve a guardar como antes.

![Ajuste fino tras reiniciar en el emulador ARM](grain-inactive.png)

Con el primer diagnóstico, la pantalla muestra el nivel guardado aunque esté inactivo. Confirmar el mismo valor no hace nada. Cambia de Off a Bajo para activarlo. Cargar una película manualmente también puede activar el efecto. Comprueba el JPEG ampliado, ya que el directo no muestra el grano de foto.

## Comprobación sin USB

1. Arranca en P sin pulsar DISP. Usa una escena fija, disparo simple, la misma película, encuadre, formato, tamaño y calidad. Empieza con RAW+JPEG, sin Live LUT ni textura de vídeo. Para repetir las condiciones anteriores puedes usar Portra 400 al 60 %.
2. En **Ajuste fino**, elige tipo Lumix y activa **Grano (fotos) → Bajo**. Anota el número superior del historial, o cero si está vacío. Cierra, suelta el disparador y espera cinco segundos.
3. Haz **una sola foto**. Espera al final de las escrituras. Anota todas las filas nuevas en orden ascendente, con sus MP, nivel, resultado y tiempos. Un RAW+JPEG cuenta como una exposición. Si no aparece ningún pase, sale un aviso o la cámara deja de responder, detente. Si ves varios pases, repite el disparo aislado tras cinco segundos de reposo y compara el número y orden de sus tamaños. Si varían o no se pueden distinguir, conserva los datos por pase y detén la prueba.
4. Usa el último disparo aislado como referencia. Si hay espacio para conservar la referencia, la serie y la recuperación en 16 filas, espera al menos cinco segundos desde el final de las escrituras y haz una ráfaga de unas tres fotos. Cuenta las exposiciones en reproducción. Anota los pases nuevos. No alargues la ráfaga para forzar un cambio.
5. Vuelve a disparo simple. Tras cinco segundos de reposo haz una sola foto y comprueba si vuelve Lumix. Las flechas recorren el historial y Fn2 vuelve atrás. No pulses SET en el Monitor de RAM. Revisa los datos antes de apagar y deja el grano en Off al terminar.
6. Si necesitas aislar la influencia del formato, compara disparos simples en RAW+JPEG y solo JPEG con idéntico tamaño y encuadre. Restablece la calidad original al terminar. Obtén una referencia nueva para cada cambio de formato, tamaño o nivel.

## Leer cada fila

**MP** es el ancho por el alto de la imagen procesada, redondeado a décimas de megapíxel. El guion indica que el tamaño no está disponible. Este dato ayuda a distinguir pases de diferente tamaño. Se desconoce el destino de cada uno. La numeración se reinicia al arrancar NOVA y es independiente del contador de disparos y del nombre del JPEG.

| Resultado | Decisión al comenzar el pase |
| --- | --- |
| Lumix | NOVA aplicó el cálculo de Lumix a la luminancia. |
| Rough / cola | La rutina conservó Rough al detectar más peticiones que pases iniciados. |
| Rough / espera | La cola dejó de ir por delante y sigue vigente la espera para volver a Lumix. |
| Nativo | La petición no llevaba la marca de efecto forzado por NOVA. Se trata por separado. |

La primera fila **Rough / cola** señala la primera sustitución visible por acumulación de peticiones. **Rough / espera** puede continuar después. La reanudación requiere al menos 1.500 ms entre el final de la última banda y la decisión del pase siguiente. La separación entre pulsaciones no basta para predecirla.

| Columna en ms | Qué incluye |
| --- | --- |
| Tramo | Desde la entrada de la primera banda, antes de la mezcla nativa, hasta el final de la última. Incluye las pausas entre bandas. |
| Trabajo | Suma de los intervalos dentro de la rutina de cada banda. Incluye la mezcla nativa y cualquier espera mientras se ejecuta la rutina. |
| Extra | Parte de Trabajo desde que vuelve la mezcla nativa hasta el final de cada banda Lumix. Incluye cálculo, copia de crominancia y operaciones de caché. Vale cero si se conservó el resultado nativo. |

**Extra ya está incluido en Trabajo.** Tramo menos Trabajo aproxima las pausas entre bandas. El reloj tiene resolución de milisegundos. Un cero es válido. Con una foto aislada confirmada se pueden sumar los trabajos de sus pases y, por separado, los extras. No sumes los tramos para deducir la espera total. Faltan los intervalos entre pases, el enfoque y parte de la codificación y escritura. Tampoco se mide cuándo vuelve a responder el disparador.

El registro se llena automáticamente con Lumix activo. Rough manual y Off no producen filas. **Últimas 16** indica que se han sobrescrito filas. **Registro incompleto** permanece hasta reiniciar si se rechazó una petición, cambió el tamaño o nivel durante un pase o se perdió una medición. En ese caso no atribuyas el resultado a una fotografía concreta.

## Qué se ha medido en la GX80

El primer diagnóstico [488dfc1](https://github.com/lpla/nova/commit/488dfc124ad72de6534d63696df2827cccaea54f) mostró dos filas tras la prueba en RAW+JPEG. El operador indicó que había reiniciado la cámara y que el grano parecía inactivo hasta cambiar los ajustes. La lectura posterior se conserva aparte. Ambos pases leídos por USB tenían dos bandas y el historial no indicaba pérdidas.

| Observación | Pase | Resultado | Tramo | Trabajo | Extra |
| --- | --- | --- | ---: | ---: | ---: |
| Pantalla | 1 | Lumix Bajo | 2396 | 2320 | 2000 |
| Pantalla | 2 | Lumix Bajo | 425 | 410 | 352 |
| Cabecera USB | 1 | Lumix Bajo | 2398 | 2321 | 1999 |
| Cabecera USB | 2 | Lumix Bajo | 435 | 414 | 352 |

En esa primera prueba no se pudo determinar el número exacto de disparos ni el tamaño de las imágenes.

### Dos disparos aislados en RAW+JPEG

Con [9fc11a2](https://github.com/lpla/nova/commit/9fc11a2b1d1c00075b4e122007e325de60dfe56b) el operador hizo una sola foto y comprobó que aparecían dos filas Lumix Bajo. La lectura posterior de los contadores recuperó ambos pases completos, con dos bandas en cada uno. Un segundo disparo aislado produjo las filas 3 y 4 con los mismos tamaños, orden y efecto.

| Pase de la primera foto | MP | Resultado | Tramo (ms) | Trabajo (ms) | Extra (ms) |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 15,8 | Lumix Bajo | 2397 | 2320 | 1999 |
| 2 | 2,8 | Lumix Bajo | 433 | 415 | 352 |

La primera foto acumuló **2735 ms de trabajo**, incluidos **2351 ms de Extra** (86 %). Se desconocen el intervalo entre pases y la espera hasta el siguiente disparo. Los dos tamaños no permiten saber qué archivo o vista previa recibe cada pase. Repite la referencia si cambia la configuración. La confirmación del grano guardado tras reiniciar aún requiere una prueba específica en la cámara.

### Ráfaga de tres fotos y disparo posterior

El operador confirmó tres fotos en ráfaga y una foto suelta posterior. La velocidad L/M/H se desconoce. La segunda lectura USB conservó los 12 pases completos, incluidos los dos de la primera foto, sin pérdidas ni sobrescritura. En los seis disparos se repitió el orden 15,8 MP y 2,8 MP, con dos bandas en cada pase. El informe usó los pases 3 y 4 como referencia y el recuento del operador.

| Exposición | Pases | Resultado de ambos pases | Trabajo (ms) | Extra (ms) |
| --- | --- | --- | ---: | ---: |
| Segunda referencia | 3–4 | Lumix Bajo | 2737 | 2353 |
| Ráfaga 1 | 5–6 | Lumix Bajo | 2730 | 2351 |
| Ráfaga 2 | 7–8 | Lumix Bajo | 2736 | 2351 |
| Ráfaga 3 | 9–10 | Lumix Bajo | 2737 | 2352 |
| Foto posterior | 11–12 | Lumix Bajo | 2737 | 2352 |

**No se observó ningún cambio a Rough en esta serie.** No se pudo comprobar la vuelta de Rough a Lumix en la cámara. El trabajo acumulado de las tres fotos fue de 8203 ms, incluidos 7054 ms de Extra. Estos valores no miden la duración de la ráfaga o el vaciado del búfer.

En un [ensayo ARM](../../developer/host/test_grain_timing.py) con seis pases de dos bandas, la rutina mantuvo Lumix si las tres peticiones simuladas ya estaban presentes en la primera decisión tras una pausa. Cuando vio una petición al principio y dos más antes del segundo pase, pasó a Rough en ese segundo pase. El registro físico no incluye el contador de peticiones. El ensayo muestra por qué el número de fotos por sí solo no predice la sustitución.

## Lectura opcional en el Mac

Sin apagar la cámara, espera al final de las escrituras y cierra los menús. Conecta el USB de datos directamente al Mac con la webcam apagada. Desde `developer/`, con [libusb](ram.md#host-operation) accesible, indica la carpeta exacta de la compilación instalada. El nombre del ejemplo corresponde a la compilación de abajo. Usa un archivo nuevo para cada serie.

```sh
python3 host/grain_monitor.py --usb out/gx80-fw13/grain-ram > grain-run.json
```

El [lector](../../developer/host/grain_monitor.py) solo solicita la cabecera de 512 bytes. No busca direcciones, activa vídeo, lee imágenes, escribe en la SD ni reinicia el puerto. Rechaza cambios durante la lectura y ventanas incompletas. Por compatibilidad, la lista `shots` contiene **pases**, con `mp`, `bands`, `span_ms`, `work_ms` y `extra_ms`. En el primer diagnóstico `mp` será nulo. `overwritten` cuenta las filas sobrescritas e `incomplete` indica mediciones descartadas.

El [informe sin conexión](../../developer/host/grain_report.py) necesita el primer y último pase de una foto de referencia confirmada. En la serie anterior, la segunda referencia produjo los pases 3 y 4, seguidos de tres exposiciones en ráfaga y una de recuperación.

```sh
python3 host/grain_report.py grain-run.json --reference 3 4 --burst 3
```

Sustituye los números por los observados. Una referencia de un solo pase usa el mismo número dos veces. Omite `--burst` si el historial termina justo en la referencia. Para una serie se necesita la versión con MP. El informe exige el mismo nivel, patrón de tamaños y bandas en el mismo orden y un recuento compatible con reproducción. Si falla una condición, conserva las filas originales sin agrupar. `first_rough` identifica la primera sustitución dentro de la serie inferida. Comprueba también los pases de cada exposición por si difieren. Esta agrupación no identifica archivos.

## Repetir las pruebas de software

Desde `developer/`, con el [entorno de 1.3](build-13.md) activo y nombres de salida nuevos. Omite `fetch` si ya tienes los seis archivos verificados.

```sh
python3 -m pip install -r requirements-arm.txt -r requirements-fw13.txt
make -j2 CC=clang ram-test ram-unicorn
python3 -I tools/port13/gx80_lab.py fetch
python3 -I tools/port13/gx80_lab.py build grain-ram --ram
python3 host/test_grain_payload.py out/gx80-fw13/grain-ram
python3 host/test_grain_timing.py out/gx80-fw13/grain-ram
python3 host/test_ram_payload.py out/gx80-fw13/grain-ram
python3 host/test_restore_payload.py out/gx80-fw13/grain-ram
```

El [ensayo ARM](../../developer/host/test_grain_timing.py) ejecuta el componente enlazado con servicios simulados. Una prueba hace avanzar el reloj 7 ms en la mezcla y 11 ms en la fase adicional por banda, con una pausa de 13 ms entre ambas. El resultado es 49 ms de tramo, 36 ms de trabajo y 22 ms de extra, incluso si el reloj da la vuelta. Otra reproduce las dos filas de la pantalla inyectando tiempos sintéticos con el mismo contador de peticiones. Demuestra que un contador repetido no permite agrupar filas de forma fiable. Las [pruebas del menú](../../developer/host/test_ram.py) cubren la lectura, el historial y una sustitución entre dos pases en un ejemplo ficticio.

La [primera corrección de enlace](https://github.com/lpla/nova/commit/488dfc124ad72de6534d63696df2827cccaea54f) usa `p_memset` para evitar `__aeabi_memclr8` en LLVM 18. Al añadir MP, la [compilación de Linux](https://github.com/lpla/nova/actions/runs/53192156092) dejó 25.600 bytes antes del diario en NOVA.BIN. Se requieren 26.100 para el español. La [revisión 9fc11a2](https://github.com/lpla/nova/actions/runs/53192364919) compila también `ui.c` con `-Os` solo en el diagnóstico y deja 30.208 bytes en Linux. Se mantienen los límites y la optimización del procesado de imagen.
