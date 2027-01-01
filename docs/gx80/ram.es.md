# Diagnóstico de memoria de la GX80 con firmware 1.3

[Guía del fork](README.es.md) · [Protocolo y compilación](ram.md) · [Código del monitor](../../developer/src/ramdiag.inc) · [Lector del Mac](../../developer/host/ram_monitor.py)

**Perfil experimental independiente.** La compilación normal no ofrece este monitor. El perfil permite observar la memoria con la cámara en directo y comparar una secuencia breve de color con la webcam encendida y apagada. No hay una versión pública para instalar. Las capturas son del emulador. Las mediciones físicas indican la versión usada.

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

Las [pruebas del monitor](../../developer/host/test_ram.py) reproducen estos tamaños en modo nativo y ARM con `Bench.gx80_pool()`. Comprueban la secuencia anterior, la nueva reserva diferida, un fallo al liberar y el reinicio. El modelo manual sigue disponible para otras cifras. Todavía hace falta repetir las tres aperturas en cámara con la nueva versión. Entrar en el selector de películas sí puede reducir el bloque.

### Menos trabajo de dibujo en el monitor

En `043ca53` el monitor pedía dibujar las diez bandas de pantalla en cada vuelta. En el nuevo perfil una lectura idéntica no pide otro dibujo. Se mantienen los cambios visibles, las fases de color, los controles de cancelación, las transiciones y el refresco general de un segundo. El muestreo y la vigilancia de USB siguen en la tarea principal. Las demás herramientas conservan su animación.

Con la pantalla ya estable, el ensayo de 630 vueltas de 16 ms solicita 10 redibujos en lugar de 630. Es una cuenta de trabajo solicitado. Para medir fps hay que repetir la transferencia real en la cámara con este perfil.

### Qué queda por repetir en hardware

En una GX80 con `043ca53`, el Mac recibió 896 JPEG en 30,02 s con el menú cerrado (29,84 fps) y 147 en 6,80 s con el monitor abierto y la comparación de color (21,61 fps). Entre el primer y el último JPEG recibido de cada tanda no hubo saltos de secuencia. Se comprobaron dimensiones y marcadores y se descartaron los datos de imagen. Los dos primeros JPEG de la tanda continua eran de 1440 × 1080 y los 894 restantes de 1920 × 1080. El lector de contadores del repositorio no transfiere imágenes. Estas cifras proceden de una prueba local independiente.

Las tandas tenían duraciones y cargas distintas. Para medir el efecto del cambio hay que repetir las tres aperturas de la portada desde un arranque en frío (cero solicitudes previstas), contrastar la primera entrada en el selector y repetir los dos recorridos USB en condiciones equivalentes. Comprobar también la parada, el retorno a directo y una transferencia más larga. Un resultado de vídeo no valida la [captura fotográfica](shooting.es.md).

Si el firmware rechaza una devolución, ambas compilaciones conservan la reserva como pendiente e impiden otra hasta que se reconstruyen los grupos de memoria. Una [prueba de la versión normal](../../developer/host/test_lease.c) reproduce este fallo por simulación. El perfil de diagnóstico ya tenía la protección y cuenta el error.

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
