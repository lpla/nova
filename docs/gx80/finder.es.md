# Escala del visor de la GX80 con firmware 1.3

[English](finder.md) · [Pruebas de fotografía](photo.es.md) · [Compilación](README.es.md)

**Interfaz → Escala del visor** (en inglés, **Interface → Live view → Scale finder**) es experimental. Se activa para una sesión y queda en Off al volver a arrancar, incluso si se conserva la RAM. No modifica la selección de película, LUT, formato de foto ni estilo de Panasonic. Hasta verificar tu combinación de estilo y formato, encuadra con el LCD.

## Qué cambia

La [incidencia #55](https://github.com/frxncyyy/nova/issues/55) también se reprodujo en la portada clásica con el diagnóstico anterior. El menú completo quedaba pequeño en la esquina superior izquierda. Cambiar solo el estilo de Panasonic reducía el directo, pero la ventana de NOVA se quedaba en el mismo sitio. El indicador de color se leía bien.

* La portada conserva su diseño de 720 × 480. En el visor [el renderizador](../../developer/src/fw.c) amplía cada bloque de 2 × 2 a 3 × 3. Se obtiene un menú de 1080 × 720 con 100 píxeles transparentes a cada lado. El LCD conserva sus coordenadas y el indicador conserva su tamaño.
* [Las guías](../../developer/src/ovl.c) se calculan sobre la foto. En el estilo con la información encima del directo, una imagen 4:3 ocupa 960 × 720 a partir de x = 160. El marco de acción del 90 % va de (208, 36) a (1072, 684), con el extremo final excluido. En 3:2, 16:9 y 1:1 se simulan anchos de 1080, 1280 y 720. Las interrupciones donde hay datos nativos son intencionadas.
* Con la opción activa, en el visor con imagen reducida, en modo de vídeo o durante la grabación se ocultan las guías de NOVA, el área segura y el oscurecimiento. Falta medir esos recortes. La portada sigue centrada en los dos estilos de visor. El marco rojo de grabación usa el borde de la superficie. HDMI queda fuera de esta prueba.

## Evidencia anterior a la corrección

Una foto del ocular en 4:3 situó la esquina inferior derecha de NOVA aproximadamente al 59 % del ancho y el 67 % del alto del **directo**, excluidas las franjas negras. Un dibujo de 720 × 480 desde el origen de una superficie de 1280 × 720 predice el 58,3 % y el 66,7 %. La perspectiva y la óptica limitan la precisión.

Con el [diagnóstico anterior](https://github.com/lpla/nova/commit/0269469e2c9f7e187884bc36840041960a9003a1), en cuatro lecturas USB separadas coincidieron el índice de búfer y la dirección de salida en 443 de 443 muestras. Se observaron ambos búferes. La primera tanda solo registró el LCD. Las siguientes distinguieron el visor con menú abierto y el LCD en directo. Tras comprobar visualmente que la imagen de Panasonic era grande, el estilo leído fue 1. Para identificarlo conviene fijarse en la imagen, ya que el orden de los iconos causó confusión en la prueba.

En el visor con ese estilo, siete valores distintos del contador de fotogramas de menú dieron tiempos de dibujo de 74 a 84 ms, mediana 79 ms. La última consulta indicaba cinco aperturas y cinco devoluciones, sin expiraciones, y un máximo de 81 ms para devolver la pantalla. Las lecturas son instantáneas de contadores. El intervalo entre consultas y el tiempo de dibujo de NOVA no miden la frecuencia de barrido del panel.

## Primera prueba de la escala en una GX80

Con el [diagnóstico de 632.928 bytes](https://github.com/lpla/nova/commit/4a83e91ddc78f374254ec4ae3b02e06c2c4fce91), el operador confirmó que la portada clásica quedó centrada en el visor y volvió a ocupar el LCD completo. También funcionaron la apertura directamente en el visor, el desplazamiento por Herramientas, el cierre y la limpieza de ambas pantallas. En 4:3 con imagen grande, el marco de acción y las horizontales de 2.39:1 quedaron centrados. Al ocultar los datos con DISP se recuperaron los tramos que coincidían con iconos de Panasonic.

| Portada en el visor, diez bandas | Anterior | Escala activa |
| --- | ---: | ---: |
| Redibujos distintos observados | 7 | 7 |
| Tiempo total, mediana (intervalo) | 79 ms (74–84) | 76 ms (70–82) |
| Mediana de la conversión y presentación | 11 ms | 23 ms |
| Mediana de la limpieza de caché | 2 ms | 4 ms |

El coste de presentar la imagen aumentó. El tiempo de generar el contenido fue menor en la segunda muestra. Dos series cortas en arranques distintos no demuestran una mejora de velocidad. Las medianas por etapa se calculan por separado.

El registro real de la superficie comunicó 1280 × 720 y 5120 bytes por fila en las 28 muestras del visor y las 27 del LCD. Todas coincidieron con el búfer activo. El último cierre, observado por separado, tardó 60 ms, incluidos 22 ms de copia. Hubo 11 aperturas y 11 devoluciones, sin discrepancias de dirección ni activaciones del vigilante. **Una de las primeras diez devoluciones activó la recuperación.** El contador registraba el evento, sin medir cuánto había durado. El valor máximo de 143 ms solo incluye la vía normal. La versión medida no identificaba la pantalla ni la causa de esa espera.

El indicador de NOVA también podía cortar su propio marco. En ARM, «Doc Chrome» y el lado izquierdo del 90 % empezaban en x = 208. La [revisión posterior](https://github.com/lpla/nova/commit/75c89171cba6b1bf25a44d8cdc45c67097a7cceb) aparta el indicador de los segmentos activos al cambiar las guías, sin cambiar el ajuste de color. Conserva los huecos sobre datos de Panasonic. Ante otra espera agotada registra el número de cierre, el estado del visor, si quedaba dibujo ampliado, el tipo de solicitud y la duración.

## Repetición con el indicador corregido

En la misma GX80 con el diagnóstico de 632.688 bytes, «Doc Chrome» apareció cerca de la esquina superior izquierda del visor sin interrumpir el lado izquierdo del marco al 90 %. En el LCD apareció más cerca del centro, encima del nivel de inclinación. El indicador conserva su tamaño y busca un espacio libre en cada vista. Para distinguir la protección de los controles de Panasonic de una línea ausente, compara el mismo encuadre con y sin datos pulsando DISP brevemente.

El operador confirmó que la etiqueta se leía bien. Tras retirar las guías, repitió dos veces la secuencia de abrir en el LCD, pasar al visor, cerrar allí con medio disparo y volver al LCD. El diagnóstico acumuló tres aperturas y tres cierres en ese arranque. El último cierre tardó 70 ms, incluidos 22 ms de copia, y el máximo fue también 70 ms. Se observaron 26 muestras consecutivas en reposo con el menú cerrado, sin dibujo ampliado pendiente, con el búfer correcto, cero fallos de propiedad y cero esperas agotadas. La recuperación anterior no se repitió en esta serie corta. Su causa sigue abierta.

Para terminar, el operador revisó y amplió una foto ya guardada, volvió al directo y reinició la cámara con la opción activa. Reproducción, ampliación y directo respondieron con normalidad. **Escala del visor** volvió a Off por sí sola. En esta tanda no se probó un disparo nuevo ni se midió la frecuencia del panel.

## Memoria y refresco

El paso de fila es de 5120 bytes. Las bases son `0x0564cd00` y `0x059d0d00`. Cada superficie ocupa 3.686.400 bytes y la segunda acaba antes de `0x05d54d00`. Se reutiliza la banda de 720 × 48 × 4 = 138.240 bytes. El escalado no reserva un fotograma ni solicita memoria al grupo de reserva de NOVA.

| Perfil con LLVM 23.1.8 en macOS | Componente de SD | Margen hasta el diario de reinicio | Margen FAR | Margen de NOVA.BIN |
| --- | ---: | ---: | ---: | ---: |
| Inicial, normal | 623.444 B | 105.984 B | 1.904 B | 58.368 B |
| Inicial, diagnóstico de RAM | 632.928 B | 95.744 B | 1.904 B | 47.616 B |
| Con ajuste del indicador, normal | 623.204 B | 106.496 B | 1.904 B | 58.368 B |
| Con ajuste del indicador, diagnóstico de RAM | 632.688 B | 95.744 B | 1.904 B | 48.128 B |

Cada perfil se compiló dos veces desde [4a83e91](https://github.com/lpla/nova/commit/4a83e91ddc78f374254ec4ae3b02e06c2c4fce91) y dos desde [75c8917](https://github.com/lpla/nova/commit/75c89171cba6b1bf25a44d8cdc45c67097a7cceb). Dentro de cada pareja coincidieron binario, símbolos, informe y las 703 conversiones. La prueba de idioma usa un bloque de 26.100 bytes, por lo que quedan 69.644 bytes hasta el diario en el componente de diagnóstico de la SD. Los márgenes son independientes. No representan la RAM libre del sistema Panasonic.

[El control de pantalla](../../developer/src/disp.c) comprueba el registro de superficie, los dos identificadores, el índice, la dirección activa y la propiedad del búfer. Desde la revisión del indicador, también se verifican ancho, altura y paso de fila antes de ampliar. El cambio de salida invalida las diez bandas en la siguiente vuelta del menú, aunque el contenido sea idéntico. Cada banda de visor ocupa 72 filas. En un dibujo parcial se limpian en caché solo las filas enviadas. Se conserva el repintado preventivo de un segundo. Al volver al LCD se retira la parte sobrante. El cierre normal copia la imagen completada por Panasonic al búfer liberado. En una espera agotada o un reinicio solo se limpia una superficie si sigue siendo la prevista.

## Cierre al cambiar del visor al LCD

[Corrección del reloj](https://github.com/lpla/nova/commit/99d221bea756a4d5544376a090b50c024ea96e0c). La tarea toma la hora al empezar el bucle, procesa las teclas y solicita el cierre con una hora nueva. Después comprueba el plazo con la primera hora. Si la petición se produjo 1 ms después de esa primera lectura, la resta sin signo daba 4.294.967.295 ms. El código anterior iniciaba la limpieza inmediatamente. Se ha reproducido en ARM al cerrar y al ceder el control a una pantalla nativa.

Ahora se descarta un intervalo de media vuelta del reloj de 32 bits o más. El siguiente sondeo vuelve a comprobar el plazo. Esta regla supone que una petición se resuelve en menos de 24,9 días. El límite de 1.500 ms y los búferes permanecen iguales.

En los dos perfiles ARM de 1.3, una presentación a los 1.499 ms finaliza el cierre una sola vez, incluso si el reloj de 32 bits vuelve a cero en mitad de la espera. Si no llega a tiempo, a los 1.500 ms NOVA limpia la superficie ampliada aunque el sensor ya indique LCD. Una presentación a los 1.501 ms deja intacto el segundo búfer y no vuelve a contar el cierre. Los tiempos se inyectan en el emulador.

El desfase podría explicar la recuperación de la cámara. El registro antiguo carece del tiempo transcurrido para confirmarlo. Falta comprobar la corrección en el cuerpo. Para buscar el desencadenante, separar cierres en LCD, en visor y al pasar de visor a LCD. Comparar × y medio disparo, con y sin escala donde sea posible. Registrar el número de cierres, las recuperaciones y el máximo de los cierres normales por serie.

## Cómo repetir la prueba

Desde `developer/`, después de [compilar los dos perfiles](README.es.md), usa los nombres del flujo de integración o sustitúyelos por tus directorios.

```sh
for profile in first ram-a; do
  python3 host/test_finder_payload.py "out/gx80-fw13/$profile"
  python3 host/test_hud_payload.py "out/gx80-fw13/$profile"
  python3 host/test_restore_payload.py "out/gx80-fw13/$profile"
done
```

[Unicorn](../../developer/host/test_finder_payload.py) ejecuta el programa ARM enlazado con bandas de prueba y memoria sintética. Se compara cada píxel, incluido el alfa cero, y se comprueban los límites exteriores y el búfer vecino. Se ensayan los dos estilos, cero bandas sin cambios, tres bandas modificadas, interrupción a mitad de dibujo, pérdida de sincronía, cambio de pantalla, cierre, esperas, reinicio y coexistencia con píxeles de Panasonic. La [prueba de guías](../../developer/host/test_hud_payload.py) recorre 540 combinaciones en cada perfil. Son cuatro formatos, nueve posiciones del selector de guía, tres de área segura y cinco cambios de vista. La GPU, los tiempos físicos, el consumo y la óptica requieren el cuerpo real.

1. En P o A con disparo simple, sin USB, Wi-Fi ni HDMI, deja 4:3 y el estilo de visor que muestra los datos sobre la imagen grande. En el LCD activa **Escala del visor**. Vuelve a la portada y acerca y retira el ojo. Comprueba los cuatro bordes, la × y la ayuda. Cierra con medio disparo.
2. Abre NOVA directamente en el visor. Navega y vuelve atrás. Comprueba que se limpian la derecha y el borde inferior al cerrar. Alterna con el LCD. Detente ante un aviso, una pantalla negra persistente o una pérdida de control.
3. En **Overlays**, si las guías están apagadas, prueba **Safe area → 90% (action)** a solas y luego **Frame guide → 2.39:1**. Compara los márgenes con la imagen 4:3. Devuelve cada ajuste a su estado inicial. Comprueba que desaparecen las líneas.
4. Si todo responde, prueba reproducción, ampliación y vuelta al directo. Vuelve a encender sin pulsar DISP y confirma que la opción vuelve a Off. Para regresar antes al dibujo anterior desactívala desde el LCD.
