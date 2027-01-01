# Objetivo D13 en la GX80 con firmware 1.3

[Guía del fork](README.es.md) · [English](lens.md) · [Perfil de diagnóstico](ram.es.md) · [Lector](../../developer/src/lensdiag.inc)

**Pendiente de contrastar en la cámara.** Queremos comprobar si el zoom y el fijo se distinguen incluso cuando ambos están a 25 mm. El perfil de diagnóstico `--ram` reúne las tres herramientas en la misma compilación. Si tenías el prototipo independiente de D13, la entrada se ha movido a **Herramientas → Objetivo D13**. La compilación normal no incluye esta pantalla.

![Ejemplo en el simulador ARM con un zoom ficticio y dial P](lens.png)

La imagen procede del simulador. Los datos «SIM ZOOM», 12–32 mm y los códigos son un ejemplo. Usa la inscripción de tus objetivos para comprobar lo que dice la cámara.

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
- **En pausa** indica que falla una condición de lectura, por ejemplo pantalla distinta del directo, grabación, señal de tarjeta ocupada, disparador, webcam o código de avance 13. El indicador de acceso a tarjeta es orientativo. **Sin objetivo**, **Sin bloque válido**, **Cambio detectado**, **Nombre no válido** o **Rango no válido** descartan la identidad anterior. Sal y vuelve al directo. Evita desmontar la óptica para forzar un cambio en el panel.
- D13 funciona solo con su panel abierto. No cambia la película, la LUT, el enfoque, la exposición ni los ajustes guardados. No crea archivos ni publica la identidad por USB. Las [recetas por objetivo](README.es.md#recetas-por-objetivo) siguen en el simulador. Antes de plantear su activación en 1.3 faltan las lecturas repetidas y comprobar el estado de disparo fuera del menú.

## Cómo reproducir las pruebas

Desde `developer/`, prepara el [entorno de 1.3](README.es.md) y las compilaciones `first` y [`ram-a`](ram.md#linked-camera-component) de la misma revisión. En Acerca de, la versión identifica la compilación. No detecta el firmware en ejecución.

```sh
make -j2 CC=clang ram-test ram-unicorn
python3 host/test_lens_payload.py out/gx80-fw13/first
python3 host/test_lens_payload.py out/gx80-fw13/ram-a
```

El [monitor](../../developer/src/ramdiag.inc) toma como máximo una muestra cada 250 ms. Cuatro lecturas válidas e idénticas requieren al menos 750 ms. Una interrupción superior a 1,5 s o volver a entrar reinicia la cuenta. El lector comprueba los límites del bloque, nombre ASCII imprimible de 1 a 31 bytes con al menos un carácter distinto de espacio, terminador y rango ordenado de 1 a 2000 mm. Lee ambos extremos del mismo bloque y comprueba de nuevo presencia, referencia y estado. Estos filtros no garantizan la exactitud física del modelo.

Las pruebas de menú nativa y ARM comprueban salida, controles, memoria y redibujado. La [prueba del componente enlazado](../../developer/host/test_lens_payload.py) ejecuta el ARM generado para 1.3 en Unicorn con páginas de cámara sintéticas de solo lectura. Comprueba el perfil normal y, en el diagnóstico, cambios durante la lectura, datos incompletos, pausas, reinicio de la cuenta y desbordamiento del reloj. No arranca el firmware de Panasonic.
