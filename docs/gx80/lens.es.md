# Objetivo D13 en la GX80 con firmware 1.3

[Guía del fork](README.es.md) · [English](lens.md) · [Perfil de diagnóstico](ram.es.md) · [Lector](../../developer/src/lensdiag.inc)

**Una GX80 1.3, dos objetivos, siete comprobaciones del panel y dos series con el menú cerrado.** El perfil de diagnóstico `--ram` incluye **Herramientas → Objetivo D13**. El lector de Fondo observa el objetivo con el menú cerrado. No aplica recetas ni filtros. La compilación normal omite ambas lecturas.

| Panel en directo | → Última lectura con el menú cerrado |
| --- | --- |
| ![Objetivo D13 en el emulador](lens.png) | ![D13 Fondo con 33 muestras válidas, 16 pausas y cero errores simulados](lens-background.png) |

Ambas capturas proceden de Unicorn. Reproducen el nombre y el rango comunicados por la cámara con un disparador simulado. Los contadores son un ejemplo. La película de la barra superior ya estaba seleccionada.

## Comprobar el segundo plano

1. Con la batería cargada, el zoom 12–32 extendido, dial en P y disparo simple, enciende sin pulsar DISP. Deja el grano apagado, sin USB, Wi-Fi ni HDMI. Espera diez segundos en directo, sin abrir NOVA ni tocar el disparador.
2. Mantén MENU/SET y suelta al abrir NOVA. Entra en **Herramientas → Objetivo D13** y pulsa **→**. En **D13 / Fondo** busca `Estable 4/4`, 30 bytes, 12–32 mm y 11/11/1/8. Anota también OK, Pausa y Error. Espera cinco segundos. Todo debe permanecer fijo. Con **←** vuelves al panel en directo, que empieza a contar de nuevo.
3. Cierra con la ×, espera cinco segundos, mantén medio disparo un segundo y suelta. Espera al menos seis segundos sin tocar nada. Repite el paso 2. Esperamos 4/4, más muestras válidas y más pausas, sin nuevos errores. Usa la × para que el cierre no introduzca otro medio disparo.
4. Si lo anterior funciona, haz una foto RAW+JPEG, espera al fin de la escritura y seis segundos más. Comprueba los contadores otra vez, el visor, la reproducción ampliada y que se mantiene el color. Para probar el fijo, apaga y espera al indicador antes del cambio. En A repite con el 25 mm. Debe mostrar 15 bytes, 25–25 mm y 16/16/1/8. Cada arranque parte de cero.

Si aparece un aviso, hay pérdida de control, cambia el color o no se recupera 4/4, interrumpe la serie y anota la pantalla, el paso y los contadores. No provoques fallos de tarjeta ni retires el objetivo con la cámara encendida.

| Indicador de Fondo | Interpretación desde el arranque |
| --- | --- |
| OK | Muestras válidas acumuladas. El 4/4 superior mide solo la racha actual. |
| Pausa | Intentos omitidos por las condiciones de la cámara. Puede haber pausas al arrancar. |
| Error | Lecturas descartadas, por ejemplo por ausencia de objetivo, cambio durante la lectura, referencia desconocida o datos incompletos. |
| Sin muestras | Aún no se ha registrado ningún intento con el menú cerrado. |

Son muestras, no fotos. Una pausa o un rechazo borra la identidad anterior. Abrir el menú congela el último resultado, aunque sea una pausa. Las teclas de navegación, incluido MENU, no lo sustituyen. Se conserva solo en RAM. La variación de los contadores tras disparar permite comprobar la recuperación, sin distinguir por sí sola el tiempo de escritura del tiempo de protección.

## Resultados de Fondo en la GX80

Lecturas comunicadas por el operador en una cámara con el [diagnóstico de Fondo](https://github.com/lpla/nova/commit/9fffd51), sin USB. Los contadores son acumulados desde cada encendido. Las dos fotos en ráfaga fueron accidentales y se registran aparte de la toma suelta.

| Objetivo y modo | Momento | OK | Pausa | Error |
| --- | --- | ---: | ---: | ---: |
| 12–32 en P | Primer directo | 10 | 0 | 0 |
| 12–32 en P | Tras medio disparo | 24 | 37 | 0 |
| 12–32 en P | Tras dos fotos en ráfaga | 53 | 80 | 0 |
| 12–32 en P | Tras revisar la serie y hacer una foto suelta | 101 | 184 | 0 |
| Fijo de 25 en A | Nuevo arranque | 6 | 0 | 0 |
| Fijo de 25 en A | Tras la toma suelta | 15 | 44 | 0 |

Con el zoom el operador indicó que la revisión, el visor y la toma suelta fueron bien. Con el fijo confirmó al arrancar 4/4, `LUMIX G 25/F1.7`, 15 bytes, 25–25 mm y 16/16/1/8. Tras la foto hubo nueve muestras válidas más y cero rechazos. La última respuesta solo recogía contadores. Quedan sin confirmar la racha final de 4/4, el color y la revisión del fijo. Las pausas agrupan varias condiciones. No equivalen a fotogramas perdidos ni permiten cronometrar el enfoque. Las [cinco mejoras de fotografía](photo.es.md) son posteriores a este diagnóstico.

## Por qué aparecía «Invalid block 0/4»

Con `f930887`, el panel indicaba objetivo presente pero rechazaba la referencia antes de leer el nombre. Mostraba `Invalid block 0/4`, `No identification` y los códigos 11/11/1/8. El contador mide lecturas válidas consecutivas. El aviso afecta a los datos del objetivo y no indica un problema con la SD.

Con el menú cerrado, una lectura independiente en directo devolvió `0x00059000`. En una segunda comprobación, la referencia coincidió antes y después de leer `[LUMIX G VARIO 12-32/F3.5-5.6  ]` (30 bytes, dos espacios finales) y los extremos 12 y 32 mm. Coinciden con el zoom montado. Estas lecturas no acreditan todavía cuatro muestras seguidas en el panel ni la posición del anillo.

La primera prueba ARM colocaba el modelo en `0x021A1000`, dentro de un intervalo supuesto de 29 a 64 MiB. La ubicación real quedaba fuera. El [perfil de diagnóstico de 1.3](../../developer/build.sh) ahora exige la referencia exacta verificada en esa cámara. Si cambia, D13 muestra **Ref. desconocida** y descarta la identificación sin leer el bloque. Anota el aviso y detén la serie. Puede aparecer con otro objetivo o después de reiniciar.

## Lecturas en la cámara con la corrección

Con `230bef1` y el USB desconectado se observaron estas lecturas en la pantalla de la cámara. Las posiciones del anillo son aproximadas. Esa revisión solo leía con el panel abierto. Las recetas automáticas siguen desactivadas.

| Pasos | Óptica y prueba | Resultado comunicado |
| --- | --- | --- |
| 1 | Zoom, P, primer arranque | **4/4**, LUMIX G VARIO 12-32/F3.5-5.6, 30 bytes, 12–32 mm |
| 2 y 3 | Zoom en torno a 25 mm, P, antes y después de reiniciar | **4/4** en ambos, mismo objetivo y códigos 11/11/1/8 |
| 4 | Fijo de 25 mm, P | **4/4**, LUMIX G 25/F1.7, 15 bytes, 25–25 mm y 11/11/1/8 |
| 5 y 6 | Fijo de 25 mm, A, antes y después de reiniciar | **4/4** en ambos, mismo objetivo y 16/16/1/8 |
| 7 | Vuelta al zoom, P | **4/4**, 30 bytes, 12–32 mm y 11/11/1/8 |

Con el cambio de P a A solo variaron los códigos de dial y modo. Esta serie del panel abierto cubre un cuerpo y dos objetivos. Los resultados con el menú cerrado se detallan por separado.

El [ensayo de recetas en ARM](../../developer/host/test_recipes.py) utiliza [los dos nombres y rangos observados](../../developer/host/lens_samples.py) en una tarjeta virtual. Con el grano desactivado se recuperó Classic Chrome para el zoom y Portra 400 para el fijo tras reiniciar. Eliminar los dos espacios finales o alterar el rango del zoom dejó la óptica sin asignación. Estas pruebas de selección de película se realizaron solo en el simulador.

## Repetir la serie del panel en directo

Con el diagnóstico instalado, batería suficiente y sin USB, Wi-Fi ni HDMI, deja disparo simple, sin grabar. No necesitas hacer fotos, activar el grano ni cambiar la película. Espera al final de las escrituras. **Para cambiar de objetivo apaga la cámara y espera a que se apague el indicador.** No la enciendas sin objetivo para esta serie.

1. Con el zoom montado y extendido en posición de uso, pon el dial en P y enciende sin pulsar DISP. Espera al directo. Mantén MENU/SET para abrir NOVA, suéltalo y entra en **Herramientas → Objetivo D13**.
2. Espera a **Estable 4/4** y deja pasar dos segundos más. Copia el texto entre corchetes, incluidos los espacios, el número de bytes, los dos extremos en mm y los cuatro códigos. También sirve una foto del panel tomada con otro dispositivo. Si tras cinco segundos sigue en pausa, cambia sin parar o hay un aviso, apunta el estado y detén la prueba.
3. Vuelve con Fn2 o Atrás y cierra con la ×. Para cada fila de la tabla cambia solo lo indicado con el menú cerrado y abre de nuevo el panel. Si 18 o 25 mm no están marcados, anota la posición aproximada. Si el zoom no cubre alguna focal, elige otra dentro de su rango e indícala.

| Lectura | Objetivo | Dial | Cambio respecto a la fila anterior |
| --- | --- | --- | --- |
| 1 | Zoom, unos 18 mm | P | Arranque inicial |
| 2 | Zoom, unos 25 mm | P | Solo la focal |
| 3 | Zoom, unos 25 mm | P | Apagar y encender. Recuperar la focal si cambia |
| 4 | Fijo de 25 mm | P | Cambiar de objetivo con la cámara apagada |
| 5 | Fijo de 25 mm | A | Solo el dial |
| 6 | Fijo de 25 mm | A | Apagar y encender |
| 7 | Zoom, unos 18 mm | P | Volver al zoom con la cámara apagada |

Ficha para cada fila, por ejemplo `1 · [SIM ZOOM] · 8 bytes · 12–32 mm · Dial 11 · Modo 11 · Cámara 1 · Disparo 0 · 4/4`. En una segunda serie opcional, si ya usas C, compara A → C → A con el mismo objetivo. Anota por separado la memoria indicada por Panasonic. No guardes ni sobrescribas memorias para esta prueba.

## Qué se puede concluir

- El rango corresponde a los extremos declarados del modelo. La focal instantánea se apunta a mano. Buscamos el mismo nombre y rango en 1, 2, 3 y 7, y otra pareja estable en 4, 5 y 6. Dos unidades del mismo modelo pueden ser indistinguibles.
- **Dial** es el código del último evento y puede ir retrasado. **Modo** es el modo efectivo. La [cabecera de estado](../../developer/src/gx80_state.h) sugiere 11/11 en P y 16/16 en A. **Cámara** y **Disparo** son códigos de estado y avance. Un 4/4 con Dial y Modo distintos solo acredita que la discrepancia se repite. No permite identificar C1, C2 o C3.
- **En pausa** indica que falla una condición de lectura, por ejemplo pantalla distinta del directo, grabación, señal de tarjeta ocupada, disparador, webcam o código de avance 13. El indicador de acceso a tarjeta es orientativo. **Sin objetivo**, **Ref. desconocida**, **Cambio detectado**, **Nombre no válido** o **Rango no válido** descartan la identidad anterior. Sal y vuelve al directo. Evita desmontar la óptica para forzar un cambio en el panel.
- D13 no cambia película, LUT, enfoque, exposición ni ajustes guardados. No crea archivos ni publica la identidad por USB. Las [recetas por objetivo](README.es.md#recetas-por-objetivo) siguen en el simulador.
- **Fondo** exige directo, dial y modo coincidentes en P o A, tarjeta disponible y ausencia de grabación, webcam y prueba de RAM activa. Espera cuatro segundos desde la última pulsación de disparo observada, incluso si cae entre dos muestras. Con una tecla de navegación pulsada o durante la cesión al menú nativo S9, se conserva la última lectura.

## Cómo reproducir las pruebas

Desde `developer/`, prepara el [entorno de 1.3](README.es.md) y las compilaciones `first` y [`ram-a`](ram.md#linked-camera-component) de la misma revisión. En Acerca de, la versión identifica la compilación. No detecta el firmware en ejecución.

```sh
make -j2 CC=clang ram-test ram-unicorn
make -j2 CC=clang out/arm-lab.bin out/fixture.bin
NOVA_TEST_ARM=1 python3 host/test_recipes.py
python3 host/test_lens_payload.py out/gx80-fw13/first
python3 host/test_lens_payload.py out/gx80-fw13/ram-a
```

El [monitor](../../developer/src/ramdiag.inc) toma como máximo una muestra cada 250 ms. Cuatro lecturas válidas e idénticas requieren al menos 750 ms. En el panel, una interrupción superior a 1,5 s o volver a entrar reinicia la cuenta. En Fondo la racha se rompe al abrir el menú o tras más de 450 ms entre muestras. El lector comprueba la referencia antes de calcular las direcciones de los campos. Exige un nombre ASCII imprimible de 1 a 31 bytes con al menos un carácter distinto de espacio, terminador y rango ordenado de 1 a 2000 mm. Lee ambos extremos del mismo bloque y comprueba de nuevo presencia, referencia y estado. Estos filtros no garantizan la exactitud física del modelo.

Las pruebas de menú nativa y ARM comprueban salida, controles, memoria y redibujado. La [prueba del componente enlazado](../../developer/host/test_lens_payload.py) ejecuta el ARM generado para 1.3 en Unicorn con páginas de cámara sintéticas de solo lectura. Reproduce el zoom observado, incluidos los espacios y el código de avance 8. Comprueba qué bytes se leen, el rechazo de las direcciones vecinas y de la ubicación ficticia anterior, la recuperación, cambios durante la lectura, datos incompletos, pausas y desbordamiento del reloj. No arranca el firmware de Panasonic.

Con el menú cerrado se simulan las dos ópticas, un cambio de P a A, medio disparo y disparo completo entre muestras, tarjeta ocupada, cámara en otro modo y webcam activa. La prueba comprueba que las dos vistas son independientes y falla si D13 intenta llamar al selector de recetas, aplicar color, inyectar teclas o abrir archivos. La latencia de enfoque y disparo sigue pendiente de prueba física.
