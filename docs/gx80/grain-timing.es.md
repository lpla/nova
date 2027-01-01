# Tiempos de grano por foto en la GX80 1.3

[English](grain-timing.md) · [Pruebas de disparo](shooting.es.md) · [Monitor de RAM](ram.es.md) · [Volver a la guía](README.es.md)

**Solo en el perfil de diagnóstico `--ram`.** La opción **Herramientas → Tiempos de grano** muestra las últimas 16 fotos completas que han pasado por el procesado de Lumix, con la más reciente arriba. Se pueden consultar sin cable. En la compilación normal no se añade esta medición.

![Simulación ARM del historial de grano en español](grain-timing.png)

*Captura del simulador ARM con datos inventados para comprobar la interfaz. Ninguna cifra de la imagen es una medida de la cámara.*

## Primera comprobación sin USB

1. Arranca en P sin pulsar DISP. Usa una escena fija, disparo simple, la misma película y el mismo encuadre. Deja Live LUT y textura de vídeo desactivadas. Para comparar con las pruebas anteriores puedes usar Portra 400 al 60 %.
2. En **NOVA → Ajuste fino**, selecciona tipo **Lumix** y cambia explícitamente **Grano (fotos)** de Off a Bajo. Tras encender, ver un nivel guardado no garantiza que el efecto esté activo. Cierra el menú.
3. Haz una foto, espera a que acabe la escritura y abre **NOVA → Herramientas → Tiempos de grano**. Comprueba que hay una sola fila nueva y pone **Lumix**. Anota el número y los tres tiempos. Si no aparece, hay una alerta, un bloqueo o una discrepancia de recuento, detén la prueba. No pulses SET en el Monitor de RAM.
4. Si todo responde, cierra con medio disparo, suelta y espera cinco segundos después de la escritura. Haz una ráfaga corta de unas tres fotos. Espera al final de las escrituras. Anota las filas nuevas en orden de número y compáralas con el número de fotos en reproducción. El RAW y el JPEG de una captura cuentan como una sola toma.
5. Vuelve al disparo simple y, tras otros cinco segundos de reposo, haz una foto más. Comprueba si vuelve a aparecer **Lumix**. Si no hubo sustitución en la ráfaga, anota ese resultado sin alargarla. Utiliza las flechas izquierda y derecha para recorrer el historial y Fn2 para volver.
6. Si la primera serie sale bien, puedes repetirla con **Estándar**. Anota los números inicial y final de cada serie. Deja el grano en Off al terminar. Consulta o lee los resultados antes de apagar la cámara.

**No hace falta armar una prueba.** El registro se llena mientras Lumix está activo. Seleccionar Rough a mano o apagar el grano desactiva la rutina observada. En esos casos no se genera una fila de referencia. Se conservan las filas anteriores hasta que otras las sustituyen o se reinicia NOVA. La numeración es local a la sesión y no corresponde al contador del obturador ni al nombre del JPEG.

## Leer cada fila

| Resultado | Qué decidió NOVA al comenzar esa foto |
| --- | --- |
| Lumix | Aplicó el cálculo de Lumix sobre la luminancia. |
| Rough / cola | Dejó el resultado Rough porque había más peticiones que fotos iniciadas. |
| Rough / espera | La cola dejó de ir por delante, pero seguía vigente la espera para volver a Lumix. |
| Nativo | La petición no llevaba la marca de efecto forzado por NOVA. No se atribuye al cambio automático a Rough. |

El paso de una fila Lumix a una fila **Rough / cola** identifica la primera sustitución visible. **Rough / espera** puede continuar varias fotos después. El criterio de reanudación son 1.500 ms desde el final de la última banda hasta la decisión de la foto siguiente. No equivale al intervalo entre pulsaciones. La velocidad de disparo por sí sola no determina el cambio.

| Columna en ms | Qué incluye |
| --- | --- |
| Tramo | Desde la entrada en la primera banda, antes de la mezcla nativa, hasta el final de la última banda. Incluye las pausas entre bandas. |
| Trabajo | Suma de los intervalos dentro de la rutina de cada banda. Incluye la mezcla nativa y cualquier espera mientras se ejecuta la rutina. |
| Extra | Parte de Trabajo desde que vuelve la mezcla nativa hasta el final de cada banda Lumix. Incluye el cálculo, la copia de crominancia y las operaciones de caché. Vale cero si se conservó el resultado nativo. |

No sumes las tres columnas. **Tramo − Trabajo** aproxima la espera entre bandas. **Extra** ya está incluido en Trabajo. Son milisegundos del reloj de la cámara con resolución limitada. Un cero es válido. Ni el enfoque, ni el tiempo completo de codificación y escritura, ni el momento en que vuelve a responder el disparador se miden aquí.

Si aparece **Registro incompleto**, alguna petición se rechazó, cambió de tamaño o nivel antes de acabar, o no se pudo reconocer una foto completa. Se descartan las mediciones dudosas. El aviso permanece hasta reiniciar. No asignes las filas a archivos concretos cuando falten tomas. **Últimas 16** significa que las más antiguas ya se han sobrescrito.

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

El [ensayo ARM](../../developer/host/test_grain_timing.py) ejecuta el componente enlazado y sustituye los servicios físicos por entradas controladas. Una prueba de dos bandas hace avanzar el reloj 7 ms en la mezcla y 11 ms en la fase adicional por banda, con una pausa de 13 ms entre ambas. El resultado esperado es 49 ms de tramo, 36 ms de trabajo y 22 ms de extra, incluso si el reloj da la vuelta. También se ensayan los tres niveles, la recuperación a 1.500 ms, la reproducción, las bandas no válidas, 40 fotos seguidas y un reinicio. El [simulador del menú](../../developer/host/test_ram.py) comprueba por separado la consulta, las lecturas parciales y el cierre. La duración real y la correspondencia entre filas y fotos requieren una GX80.

La [verificación de 488dfc1](https://github.com/lpla/nova/actions/runs/53189893725) pasó en Linux con LLVM 18. El primer intento falló porque el compilador emitió una llamada a `__aeabi_memclr8` al inicializar una fila vacía. La [corrección](https://github.com/lpla/nova/commit/488dfc124ad72de6534d63696df2827cccaea54f) usa la función de la plataforma `p_memset`. Conserva los límites de memoria y no requiere añadir bibliotecas al enlazar.

## Lectura opcional en el Mac

Sin apagar la cámara, espera al final de las escrituras y cierra los menús. Conecta el USB de datos directamente al Mac. No inicies la webcam. Con la [dependencia USB del lector](ram.md#host-operation) disponible, usa el directorio exacto de la compilación instalada. Un binario recompilado con otras herramientas puede situar la cabecera en otro lugar.

```sh
python3 host/grain_monitor.py --usb out/gx80-fw13/grain-ram
```

El [lector](../../developer/host/grain_monitor.py) consulta únicamente la cabecera de 512 bytes, sin buscar direcciones, activar vídeo, leer imágenes, escribir en la SD ni reiniciar el puerto USB. Imprime JSON en orden de captura, con `bands`, `span_ms`, `work_ms` y `extra_ms`. `overwritten` indica cuántas filas antiguas salieron del historial e `incomplete` avisa de mediciones descartadas. Si cambia la serie durante la lectura, se reinicia NOVA o no llega la ventana completa, el lector se detiene. Deja de disparar y comprueba la pantalla antes de repetir. La consulta en la cámara funciona sin el Mac.
