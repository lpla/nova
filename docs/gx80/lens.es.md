# Objetivo D13 en la GX80 con firmware 1.3

[Guía del fork](README.es.md) · [English](lens.md) · [Perfil de diagnóstico](ram.es.md) · [Lector](../../developer/src/lensdiag.inc)

**Siete de siete comprobaciones en una GX80 1.3.** El panel corregido distingue el zoom 12–32 mm del fijo de 25 mm incluso con el zoom en torno a 25 mm. El perfil de diagnóstico `--ram` incluye **Herramientas → Objetivo D13** junto con los monitores de memoria y grano. La compilación normal omite esta pantalla.

![Ejemplo en el simulador ARM con un zoom ficticio y dial P](lens.png)

La imagen procede del simulador. Los datos «SIM ZOOM», 12–32 mm y los códigos son un ejemplo. Usa la inscripción de tus objetivos para comprobar lo que dice la cámara.

## Por qué aparecía «Invalid block 0/4»

Con `f930887`, el panel indicaba objetivo presente pero rechazaba la referencia antes de leer el nombre. Mostraba `Invalid block 0/4`, `No identification` y los códigos 11/11/1/8. El contador mide lecturas válidas consecutivas. El aviso afecta a los datos del objetivo y no indica un problema con la SD.

Con el menú cerrado, una lectura independiente en directo devolvió `0x00059000`. En una segunda comprobación, la referencia coincidió antes y después de leer `[LUMIX G VARIO 12-32/F3.5-5.6  ]` (30 bytes, dos espacios finales) y los extremos 12 y 32 mm. Coinciden con el zoom montado. Estas lecturas no acreditan todavía cuatro muestras seguidas en el panel ni la posición del anillo.

La primera prueba ARM colocaba el modelo en `0x021A1000`, dentro de un intervalo supuesto de 29 a 64 MiB. La ubicación real quedaba fuera. El [perfil de diagnóstico de 1.3](../../developer/build.sh) ahora exige la referencia exacta verificada en esa cámara. Si cambia, D13 muestra **Ref. desconocida** y descarta la identificación sin leer el bloque. Anota el aviso y detén la serie. Puede aparecer con otro objetivo o después de reiniciar.

## Lecturas en la cámara con la corrección

Con `230bef1` y el USB desconectado se observaron estas lecturas en la pantalla de la cámara. Las posiciones del anillo son aproximadas. El panel solo identifica el objetivo mientras está abierto. Las recetas automáticas siguen desactivadas.

| Pasos | Óptica y prueba | Resultado comunicado |
| --- | --- | --- |
| 1 | Zoom, P, primer arranque | **4/4**, LUMIX G VARIO 12-32/F3.5-5.6, 30 bytes, 12–32 mm |
| 2 y 3 | Zoom en torno a 25 mm, P, antes y después de reiniciar | **4/4** en ambos, mismo objetivo y códigos 11/11/1/8 |
| 4 | Fijo de 25 mm, P | **4/4**, LUMIX G 25/F1.7, 15 bytes, 25–25 mm y 11/11/1/8 |
| 5 y 6 | Fijo de 25 mm, A, antes y después de reiniciar | **4/4** en ambos, mismo objetivo y 16/16/1/8 |
| 7 | Vuelta al zoom, P | **4/4**, 30 bytes, 12–32 mm y 11/11/1/8 |

Con el cambio de P a A solo variaron los códigos de dial y modo. Esta serie cubre un cuerpo y dos objetivos. No prueba otros modelos ni la detección en segundo plano durante una sesión de fotos.

El [ensayo de recetas en ARM](../../developer/host/test_recipes.py) utiliza [los dos nombres y rangos observados](../../developer/host/lens_samples.py) en una tarjeta virtual. Con el grano desactivado se recuperó Classic Chrome para el zoom y Portra 400 para el fijo tras reiniciar. Eliminar los dos espacios finales o alterar el rango del zoom dejó la óptica sin asignación. Estas pruebas de selección de película se realizaron solo en el simulador.

## En la cámara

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
- D13 funciona solo con su panel abierto. No cambia la película, la LUT, el enfoque, la exposición ni los ajustes guardados. No crea archivos ni publica la identidad por USB. Las [recetas por objetivo](README.es.md#recetas-por-objetivo) siguen en el simulador. El siguiente paso en 1.3 es comprobar la detección con el menú cerrado y su pausa durante el disparo o la escritura, sin aplicar ajustes.

## Cómo reproducir las pruebas

Desde `developer/`, prepara el [entorno de 1.3](README.es.md) y las compilaciones `first` y [`ram-a`](ram.md#linked-camera-component) de la misma revisión. En Acerca de, la versión identifica la compilación. No detecta el firmware en ejecución.

```sh
make -j2 CC=clang ram-test ram-unicorn
make -j2 CC=clang out/arm-lab.bin out/fixture.bin
NOVA_TEST_ARM=1 python3 host/test_recipes.py Recipes.test_gx80_models_at_25_mm_after_restart
python3 host/test_lens_payload.py out/gx80-fw13/first
python3 host/test_lens_payload.py out/gx80-fw13/ram-a
```

El [monitor](../../developer/src/ramdiag.inc) toma como máximo una muestra cada 250 ms. Cuatro lecturas válidas e idénticas requieren al menos 750 ms. Una interrupción superior a 1,5 s o volver a entrar reinicia la cuenta. El lector comprueba la referencia antes de calcular las direcciones de los campos. Exige un nombre ASCII imprimible de 1 a 31 bytes con al menos un carácter distinto de espacio, terminador y rango ordenado de 1 a 2000 mm. Lee ambos extremos del mismo bloque y comprueba de nuevo presencia, referencia y estado. Estos filtros no garantizan la exactitud física del modelo.

Las pruebas de menú nativa y ARM comprueban salida, controles, memoria y redibujado. La [prueba del componente enlazado](../../developer/host/test_lens_payload.py) ejecuta el ARM generado para 1.3 en Unicorn con páginas de cámara sintéticas de solo lectura. Reproduce el zoom observado, incluidos los espacios y el código de avance 8. Comprueba qué bytes se leen, el rechazo de las direcciones vecinas y de la ubicación ficticia anterior, la recuperación, cambios durante la lectura, datos incompletos, pausas y desbordamiento del reloj. No arranca el firmware de Panasonic.
