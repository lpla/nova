# Diagnóstico de memoria de la GX80 con firmware 1.3

[Guía del fork](README.es.md) · [Protocolo y compilación](ram.md) · [Código del monitor](../../developer/src/ramdiag.inc) · [Lector del Mac](../../developer/host/ram_monitor.py)

**Perfil experimental independiente.** La compilación normal no ofrece este monitor. El perfil permite observar la memoria con la cámara en directo y comparar una secuencia breve de color con la webcam encendida y apagada. No hay una versión pública para instalar. Las capturas son del emulador. Las mediciones físicas indican la versión usada.

El mismo perfil incluye **Herramientas → [Tiempos de grano](grain-timing.es.md)**. Se puede consultar al terminar la ráfaga, sin armar el Monitor de RAM ni conectar la webcam.

**Herramientas → [Objetivo D13](lens.es.md)** muestra modelo, rango y códigos de modo. Pulsa **→** para consultar la [última lectura con el menú cerrado](lens.es.md#comprobar-el-segundo-plano) y **←** para volver al panel en directo. Funciona sin USB ni aplicación automática de filtros.

## Qué mide la pantalla

Mantén pulsado **MENU/SET** para abrir NOVA y entra en **Herramientas → Monitor de RAM**. Con NOVA en inglés, busca **Tools → RAM monitor**. Abrir la pantalla permite consultar la memoria sin iniciar la webcam.

![Pantalla del monitor en el simulador ARM](ram-idle.png)

| Campo | Interpretación |
| --- | --- |
| Libre | Suma de bytes disponibles en el grupo 3 del sistema de la cámara. |
| Mayor bloque | Mayor petición contigua que el grupo declara disponible. Puede ser menor que el total libre. |
| Bloque mínimo | Menor valor válido observado del mayor bloque desde el arranque de esta sesión. El informe del Mac también separa los mínimos por fase. |
| Reserva de NOVA | Bytes que NOVA ha tomado del grupo para las etiquetas del menú. |
| Rechazos | Solicitudes de las etiquetas que se han denegado. El motivo de la última solicitud aparece en el informe. |

La consulta se hace desde la tarea principal de NOVA, como máximo una vez cada 250 ms. Un guion indica que falta una lectura válida, por ejemplo durante la grabación. Un cero es una medición válida. Se pueden perder picos más breves que el intervalo de muestreo.

La portada usa una etiqueta de tamaño completo en los 24.000 bytes que NOVA ya tiene. Abrir el menú, Live LUT o el monitor desde la portada no pide memoria adicional. Al mostrar por primera vez un selector con varias películas, NOVA intenta reservar 96.000 bytes para cuatro etiquetas más. Si vuelves a la portada y entras de nuevo en el selector, conserva la decisión hasta que cierres NOVA. Si el menú recuerda que estabas en el selector y lo abre directamente, esa apertura ya puede pedir memoria.

La petición requiere un bloque de al menos 227.072 bytes para dejar un margen de 128 KiB. Con 227.071 se muestran cinco etiquetas compactas. También hay rechazos si ya hay una reserva, al grabar o si falla una llamada del sistema. Una reserva de cero con cero rechazos al abrir directamente el monitor es normal.

El grupo 3 es una parte de la memoria. Los búferes del codificador y el área de trabajo de vídeo R1 tienen otras restricciones. Los márgenes del enlazador y la región FAR se comprueban por separado en la [guía de compilación](build-13.md). Ningún valor individual permite calcular la RAM total de la cámara.

## Cómo ensayar sin conectar la cámara

Desde `developer/`, con el entorno de la [guía de compilación](README.es.md#compilar-para-firmware-13) activo, usa las pruebas de la máquina local, de Unicorn y de los detectores de errores.

```sh
python3 -m pip install -r requirements-arm.txt
make -j2 CC=clang ram-test ram-unicorn
make CC=clang ram-sanitize
```

El catálogo es sintético. Se comprueban la vuelta de los colores originales, la liberación, el límite de reserva, la grabación, una lectura fallida, el reloj al desbordarse, la pérdida de conexión y las muestras incompletas. La [prueba del componente enlazado](ram.md#linked-camera-component) ejecuta las funciones del perfil 1.3 con periféricos simulados.

### Reproducir la fragmentación observada

En una GX80 con firmware 1.3 y el perfil anterior `043ca53`, hicimos tres aperturas y cierres desde la portada sin activar la webcam ni seleccionar colores. Se recogieron 363 muestras consecutivas.

| Momento | Libre en el grupo 3 | Mayor bloque |
| --- | ---: | ---: |
| Arranque | 294.232 B | 294.224 B |
| Primera apertura | 198.224 B | 198.216 B |
| Primer cierre y dos aperturas más | 294.232 B | 198.216 B |

El grupo recuperó el total libre. El mayor bloque se quedó por debajo del umbral de las etiquetas completas. La medición es compatible con fragmentación y no permite saber si el sistema uniría bloques al recibir otra petición.

Las [pruebas del monitor](../../developer/host/test_ram.py) reproducen estos tamaños en modo nativo y ARM con `Bench.gx80_pool()`. Comprueban la secuencia anterior, la nueva reserva diferida, un fallo al liberar y el reinicio. El modelo manual sigue disponible para otras cifras. La repetición física con `b5c3f6c` se recoge abajo.

La prueba `test_gx80_repeated_home_shelf_and_colour_cycles` mantiene una misma sesión simulada durante 100 visitas a la portada y otras 100 al selector, cada una de estas últimas con las ocho fases de color. En ambos simuladores se comprobó una concesión, una devolución, 99 respuestas en modo compacto y la restauración de color en cada ciclo. Los contadores de vídeo son sintéticos. Este ensayo no reproduce la transferencia USB.

### Menos trabajo de dibujo en el monitor

En `043ca53` el monitor pedía dibujar las diez bandas de pantalla en cada vuelta. En el nuevo perfil una lectura idéntica no pide otro dibujo. Se mantienen los cambios visibles, las fases de color, los controles de cancelación, las transiciones y el refresco general de un segundo. El muestreo y la vigilancia de USB siguen en la tarea principal. Las demás herramientas conservan su animación.

Con la pantalla ya estable, el ensayo de 630 vueltas de 16 ms solicita 10 redibujos en lugar de 630. Es una cuenta de trabajo solicitado. La tasa de vídeo se mide por separado.

### Resultados en una GX80 con firmware 1.3

En una GX80 con `043ca53`, el Mac recibió 896 JPEG en 30,02 s con el menú cerrado (29,84 fps) y 147 en 6,80 s con el monitor abierto y la comparación de color (21,61 fps). Entre el primer y el último JPEG recibido de cada tanda no hubo saltos de secuencia. Se comprobaron dimensiones y marcadores y se descartaron los datos de imagen. Los dos primeros JPEG de la tanda continua eran de 1440 × 1080 y los 894 restantes de 1920 × 1080. El lector de contadores del repositorio no transfiere imágenes. Estas cifras proceden de una prueba local independiente.

**Repetición con el perfil de diagnóstico [b5c3f6c](https://github.com/lpla/nova/commit/b5c3f6c049779b68f974811da3be36a8724798d0).** La tabla recoge dos arranques de la misma unidad. Debajo se documenta otra prueba posterior con conexión directa. La compilación normal aún requiere su propia prueba.

| Prueba | Lectura e interpretación |
| --- | --- |
| Tres aperturas solo de la portada | 179 lecturas consecutivas. Se mantuvieron 294.232 bytes libres y 294.224 contiguos. Cero solicitudes, concesiones, rechazos y devoluciones. |
| Dos visitas al selector tras otro arranque | 147 lecturas consecutivas. La primera visita reservó 96.000 bytes. Al cerrar se recuperó el total de 294.232 y el bloque mayor quedó en 198.216. En la segunda, el margen de 128 KiB impidió otra reserva. Se vieron los carretes en ambos modos. |
| Vídeo con el menú cerrado, objetivo de 180 s | **Interrumpido.** 635 JPEG consecutivos, tres iniciales de 1440 × 1080 y 632 de 1920 × 1080. Último JPEG a los 21,318 s. Se recibieron 85 lecturas de memoria, todas con el bloque inicial. El cliente registró un error USB y no pudo confirmar la parada. El apagado manual funcionó normalmente. |
| Comparación breve con etiquetas compactas tras reiniciar | 181 JPEG en 6,7535 s de lector (26,71 fps entre el primero y el último), sin saltos entre ellos. Las ocho fases tuvieron seis lecturas cada una. Hubo cinco lecturas finales consecutivas en directo, sin webcam, película, LUT ni reserva. |

En la primera tentativa se recibieron 29,76 fps entre el primer JPEG y el último. El primer fallo registrado fue una transacción de recepción por `0x82` con 160.768 bytes transferidos. macOS comunicó la pérdida de conexión y volvió a detectar la cámara 421 ms después. A continuación se agotaron siete envíos por `0x01` con cero bytes transferidos y se reinició el enlace tres veces. El Mac no pudo confirmar la parada. En las últimas muestras se mantenía la memoria del grupo y no había errores del codificador.

En otra prueba, con conexión directa y una barra de batería, llegaron 816 JPEG en 27,35 s. El lector paró al observar un salto de la secuencia 815 a la 818 en 127 ms. Esta vez la cámara confirmó el reposo. El mayor bloque se mantuvo en 294.224 bytes en 108 muestras. Ninguna tanda completó los tres minutos previstos. Ambas son anteriores a los [cambios de pantalla y webcam](restoration.es.md). Se desconoce la causa de la primera desconexión. **La webcam prolongada sigue sin validar.**

**Tercera tentativa con el mismo diagnóstico b5c3f6c.** Con tres barras, sin efectos y conexión directa, el lector instrumentado recibió 980 JPEG en 32,7229 s. El primero fue de 1440 × 1080 y los otros 979 de 1920 × 1080. Llegaron 975, 976, 978, 979, 980 y 981. El lector terminó tras los tres fotogramas de seguimiento. No se registraron excepciones USB ni búferes sobrescritos. La cámara confirmó la parada y cinco muestras posteriores indicaron reposo. Las 134 muestras mantuvieron 294.232 bytes libres en el grupo 3 y un bloque máximo de 294.224, sin bloqueos del codificador ni reservas rechazadas. Falló la continuidad y se confirmó la parada. [Reproducción del salto sin cámara](restoration.es.md).

En los tramos centrales con el monitor abierto se midieron 28,07 fps sin efecto, 28,75 con Vivid, 28,28 con Vivid y LUT y 28,39 al volver al original. Se usaron los JPEG entre la primera y la última muestra de cada fase, excluyendo la transición final. La mejora observada también coincide con un cambio de conexión USB y un nuevo arranque. No se puede aislar la aportación del redibujado. La prueba no verifica el aspecto de los colores ni la [captura fotográfica](shooting.es.md).

Si el firmware rechaza una devolución, ambas compilaciones conservan la reserva como pendiente e impiden otra hasta que se reconstruyen los grupos de memoria. Una [prueba de la versión normal](../../developer/host/test_lease.c) reproduce este fallo por simulación. El perfil de diagnóstico ya tenía la protección y cuenta el error.

### Primera tanda con las correcciones de pantalla y webcam

Una GX80 con firmware 1.3 ejecutó el [diagnóstico df9cc3b](https://github.com/lpla/nova/commit/df9cc3b83d1bcf7768646fbd013085275e43e1c5). El operador comprobó arranque, cierre de NOVA por toque y medio disparo, visor, captura RAW+JPEG y reproducción ampliada. Tras otro arranque se usó el mismo lector con tres barras, sin efectos y con conexión USB directa.

Llegaron **555 JPEG de 1920 × 1080 en 18,5156 s**. La primera secuencia observada fue la 2. El único salto interno fue del 552 al 554. Llegaron los fotogramas 555–557 y el lector detuvo la prueba según lo previsto. No hubo excepciones USB ni búferes sobrescritos registrados. La cámara confirmó el reposo y cinco muestras más lo corroboraron. Tras desconectar, sin reiniciar, el operador volvió a comprobar el directo, el visor, el menú, el disparo y la reproducción.

Las 81 muestras indicaron 294.232 bytes libres en el grupo 3, 294.224 contiguos, cero solicitudes de reserva y cero bloqueos o descartes comunicados por el codificador. En las dos tandas instrumentadas quedaron sin leer dos actualizaciones de contadores durante el arranque, aparte del salto posterior de vídeo. Las muestras cubren un grupo de memoria. Pueden existir otros límites de memoria o de tiempo. Variaron la carga del Mac y el tamaño de los JPEG. La duración de cada tanda no permite ordenar las versiones por estabilidad. Las [pruebas de tiempos](restoration.es.md) reproducen ambos saltos sin cámara. No hay indicios de que se activaran las etapas de recuperación reproducidas en el emulador. Ninguna tanda alcanzó los 180 s previstos.

## Una tanda de comparación en la cámara

Para el propietario de una unidad de pruebas con el perfil de diagnóstico ya preparado. Esta guía no instala NOVA ni modifica el firmware de Panasonic.

1. Conserva aparte la tarjeta habitual. Usa una SD de pruebas sin tus ajustes, perfiles, fotos ni archivos de otros experimentos. Apaga la cámara y espera a que se apague el indicador de estado antes de retirar una tarjeta, como indica el [manual de Panasonic, página 27](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideSPA.pdf#page=27).
2. Deja un objetivo montado, el dial en P, batería cargada, vista en directo, sin grabar, sin Wi-Fi ni HDMI. Conecta un cable USB de datos al Mac. Cierra NOVA Webcam, capturadoras y otros clientes USB. No actives la webcam en el menú.
3. Entra en **Herramientas → Monitor de RAM**. Para una primera observación basta con dejar esta página abierta. Para la serie automática parte con película, Live LUT y webcam desactivadas, intensidades mayores que cero y dos o tres barras de batería. La prueba rechaza una batería desconocida. Pulsa **SET una vez dentro del monitor**. Debe aparecer **Esperando al Mac**. Caduca a los cinco minutos.
4. Mientras siga esperando, inicia una sola ejecución de comparación en el Mac. Sigue el apartado de [operación del lector](ram.md#host-operation) si estás en el ordenador. Para que otra persona dirija la prueba, avísala en este punto. Deja la escena quieta y evita tocar los controles hasta que termine.
5. El monitor solo comienza la serie cuando detecta producción MJPEG y una nueva señal de actividad del ordenador. El programa de la cámara no admite una orden para pulsar botones ni elegir un archivo desde el Mac. **Fn2** o una media pulsación del disparador permiten cancelar la previsualización. El lector intenta detener el flujo que inició.

![Monitor listo para la conexión](ram-armed.png)

### Orden y duración

Se observa primero el menú sin webcam. Después se recorren estas cuatro fases con webcam y, tras confirmar la parada, las mismas cuatro sin ella. Cada fase dura aproximadamente 1,5 segundos. Hay tiempo adicional de arranque, parada y recuperación.

| Fase | Color activo |
| --- | --- |
| Base | Ajustes iniciales, sin película ni LUT de NOVA |
| Película | Vivid, estilo integrado de curva y color |
| Película y LUT | Vivid más la primera tabla residente de NOVA |
| Comparación A | Regreso al color inicial dentro de la previsualización |

![Vivid y LUT con la webcam simulada](ram-pair.png)

Se reutilizan los dos búferes de comparación de DISP. No se pulsa SET para confirmar un color, no se añaden recientes y el ensayo no solicita guardar ajustes. Al terminar, NOVA cierra el menú por su vía normal. El Mac espera a ver la reserva liberada y varias lecturas posteriores. Una segunda tanda requiere volver a prepararla físicamente. El controlador no deja una tarea en segundo plano.

## Cuándo detenerse

- Si la vista en directo, el monitor o el estado de batería no son los esperados, no inicies la serie. Mantén la tarjeta habitual intacta.
- Si se cancela, hay un error de USB, el contador se detiene o falta alguna fase, conserva el informe como prueba incompleta. Si la parada no está confirmada, comprueba la cámara antes de repetir. La desconexión del cliente puede requerir intervención física.
- El modo de prueba puede cambiar temporalmente la salida de vídeo. El [programa de webcam](../webcam.md#pauses-menus-and-battery) tiene sus propias pausas y su mecanismo de parada al perder el cliente. Tras una parada válida en el punto intermedio, la serie local sin webcam puede completar sus cuatro fases aunque se cierre el lector. Fn2 permite interrumpirla.
- Si el arranque falla, apaga la cámara y espera a que cese la actividad. Vuelve a la tarjeta habitual con la cámara apagada. Para omitir NOVA en un arranque, mantén DISP pulsado al encender. No cambies la región ni ejecutes un instalador para este ensayo.

## Cómo interpretar un resultado

Compara las parejas de fases con los mismos colores. Mira el mayor bloque, la memoria total libre del grupo, el uso de etiquetas compactas y los contadores del codificador. Un bloque que se hace menor con un total parecido es compatible con fragmentación. Una caída que se repita tras varias vueltas al reposo merece una prueba específica de fugas. Una sola ejecución es insuficiente para asegurarlo.

El lector registra cabeceras y contadores. El sensor y el codificador trabajan durante la parte con webcam. El Mac no pide los JPEG, no produce una vista previa, no graba imágenes y no ofrece un servidor. La tasa de producción en cámara no mide el rendimiento de transferencia de vídeo al Mac. La navegación por catálogos grandes, las LUT externas, los cambios de objetivo y la grabación requieren pruebas aparte. La instalación normal de NOVA puede mantener sus propios archivos de arranque y configuración en la SD de pruebas.
