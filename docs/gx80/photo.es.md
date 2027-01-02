# Fotografía en la GX80 1.3

[Guía del fork](README.es.md) · [Pruebas de disparo](shooting.es.md) · [Lectura de objetivos](lens.es.md)

Estas mejoras son de laboratorio. Las pruebas físicas se hicieron en una GX80 con firmware 1.3. El operador comparó los JPEG en la cámara. La primera serie usó el [diagnóstico de fotografía de 629.408 bytes](README.es.md#compilación-con-los-cinco-controles-de-fotografía), anterior a la protección de Fn1. La repetición de la prueba de numeración usó el [diagnóstico de 629.536 bytes](https://github.com/lpla/nova/commit/0269469e2c9f7e187884bc36840041960a9003a1), que incorpora esa protección. Las pruebas de D13 en segundo plano usaron una versión anterior. Mantén una copia de la configuración antes de cambiar de versión.

## 13 · Pausa del color

En la portada clásica de NOVA, pulsa **Fn1** para suspender la película y la LUT juntas. Cierra la portada y comprueba la indicación de pausa. Para volver, abre la portada y pulsa **Fn1** otra vez. En los selectores Fn1 sigue siendo la estrella. En S9, mantén MENU/SET para llegar a la portada clásica con la combinación de apertura predeterminada.

Se suspende también el procesado de tono, mezclador, grano y textura de NOVA. El estilo propio de Panasonic sigue activo. La selección, variante, opacidad, favoritos e historiales se conservan. Se bloquea la entrada a los selectores y al ajuste fino desde la portada hasta restaurar el color. La pausa solo dura esa sesión. Al reiniciar vuelven las selecciones guardadas y sigue vigente la protección de arranque del grano.

El atajo se inhibe durante grabación, webcam, previsualización, disparo o tarjeta ocupada. Si falla la preparación de una tabla al restaurar, conserva la pausa. El simulador prueba la tabla antes y después, el arranque en frío y los bloqueos.

**En la GX80.** Con Portra 400 al 60 % y Live LUT desactivada, los JPEG de referencia y tras reanudar con Fn1 coincidieron visualmente. La foto en pausa se veía distinta. Queda por repetir la serie con una película y una LUT activas a la vez.

## 14 · Ajustes por película

1. Carga una película del catálogo con tabla propia. En **Ajuste fino** elige intensidad, variante, balance de blancos de la película, calidez, tinte y contraste. Al final de la lista pulsa **Guardar ajuste de película**. Al repetir la operación se actualiza solo esa película. Cierra NOVA y espera a que se guarden los ajustes.
2. Repite con otra película. Al seleccionarlas con SET se recupera el ajuste correspondiente. DISP previsualiza los ajustes guardados. Al cancelar o volver a A se recupera el estado anterior. Una película sin ajuste propio hereda los controles actuales y usa su variante principal.
3. **Recuperar ajuste de película** deshace cambios temporales. **Borrar ajuste de película** pide confirmación y mantiene el aspecto actual. Cada ajuste es independiente de las recetas por óptica y de la selección de Live LUT. Se conservan el nivel y tipo de grano globales. Con «Grano predeterminado» el resultado depende de la película. Las reglas anteriores de entrada V-Log siguen vigentes.

Hay hasta 16 películas con ajuste propio según el espacio del archivo de configuración. Se validan identidad, variante, límites y suma de control. Si cambia la tabla asociada a la variante, la selección puede rechazarse. Conserva una copia del CFG. La pantalla indica que el cambio está pendiente hasta que el guardado diferido lo escriba al cerrar.

**En la GX80.** Para repetir esta serie, comprueba primero que ambas películas indican **Sin ajuste**. Si aparece **Con ajuste**, guardar sustituye los valores anteriores. Mantén la misma escena y Live LUT desactivada.

| Prueba | Resultado observado |
| --- | --- |
| Guardar Portra 400 al 60 %, subir al 80 % sin guardar y recuperar el ajuste | Volvió al 60 % y la LUT siguió apagada. |
| Guardar Classic Chrome al 80 % y alternar ambas con SET, sin recuperar a mano | Portra volvió al 60 % y Classic Chrome al 80 %. |
| Hacer una foto con Classic Chrome, esperar al fin de las escrituras, apagar, encender sin DISP y disparar antes de abrir NOVA | El primer JPEG coincidió visualmente con la referencia. Classic Chrome seguía al 80 %. |
| Previsualizar Portra con DISP, cancelar con medio disparo, soltar y hacer otra foto | El JPEG coincidió con el anterior. Classic Chrome seguía al 80 % y primera en Recientes, con la LUT apagada. |

La serie cubrió la intensidad de esas dos películas. Quedan por comprobar en la cámara las variantes, el balance de blancos, el contraste y los ajustes transferidos desde otro CFG.

### Transferir solo los ajustes de película

Con el guardado doble desactivado y la cámara apagada, prepara en el Mac copias de los archivos ordinarios de origen y destino. Desde `developer/`, con Python 3.10 o posterior, ejecuta sobre esas copias

```sh
python3 tools/film_tuning.py origen.CFG peliculas.nft
python3 tools/film_tuning.py destino.CFG combinado.CFG --merge peliculas.nft
```

El programa crea un archivo nuevo, rechaza conflictos, exceso de capacidad y paquetes incompletos. No edita los originales, no incluye las LUT ni instala nada en la tarjeta. Usa el mismo catálogo en ambos equipos. Comprueba el resultado en una tarjeta virtual antes de cualquier cambio en una SD. La prueba automática reconstruye una segunda configuración y comprueba el color en ARM.

## 29 · Pulsaciones largas de Fn

**GX80 1.3.** Si tu versión permite cambiar **Mantener Fn1**, déjalo en **Off**. Para abrir NOVA recomendamos la combinación predeterminada de mantener MENU/SET. La opción anterior de abrir NOVA manteniendo Fn1 usa su propio mecanismo de repetición y no se probó en esta serie.

En **Interfaz → Pulsaciones largas** puedes asignar a Fn2, Fn3 o Fn4 la pausa del color, Películas, Live LUT, Ajuste fino o la recuperación del ajuste de la película activa. Todas parten de Off. Si una tecla ya tiene una asignación Fn A/B, prevalece esa asignación.

* En directo, mantén la tecla sola unas 55 lecturas (aproximadamente 0,55 s) y suelta para actuar. Un toque corto llega a Panasonic al soltar, durante ocho lecturas. El retraso puede importar si usas una función de enfoque mantenido. En ese caso deja el atajo en Off. AF/AE queda fuera de esta función. El disparador interrumpe el gesto.
* Fn2 se reconoce directamente. Para Fn3 y Fn4 usa **Identificar Fn3** o **Identificar Fn4** en cada arranque. Pulsa y suelta dos veces la tecla indicada y confirma con SET. Anota el código mostrado para comprobarlo. Si la cámara no da dos lecturas independientes o la tecla figura como reservada, cancela con Fn2 y deja el atajo en Off. La elección de acción se guarda. El código leído solo vive en RAM.
* En S9, con el combo predeterminado, MENU corto abre S9 en la pantalla de toma normal y MENU largo abre la portada clásica. En un submenú de Panasonic, SET corto vuelve al fabricante. El paso temporal de S9 a una pantalla nativa descarta cualquier repetición pendiente.

**Antes de probar una tecla.** Comprueba qué tiene asignado Panasonic en **Personalizar → Ajustar botón Fn → Ajuste en modo GRAB.** y anótalo. Verifica qué hace un toque corto con el atajo apagado y compáralo una vez activado. Si la función cambia o dependes de mantener la tecla pulsada para enfocar, deja el atajo en Off. Consulta el [manual de la GX80, págs. 58–59](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideENG.pdf#page=58).

**Fn2 en la GX80.** Se probó con Classic Chrome al 80 % y Live LUT desactivada.

1. Con **Mantener Fn2** en Off, un toque abrió Q.MENU. Al cambiar únicamente esa fila a **Simulación de película**, un toque siguió abriendo Q.MENU una sola vez. Mantener Fn2 alrededor de un segundo y soltar abrió los carretes sobre Classic Chrome. Medio disparo cerró el selector.
2. Con Fn2 aún pulsado tras un segundo, se apretó el disparador hasta la mitad. Se soltó primero Fn2 y después el disparador. No se abrió ninguno de los dos menús y la siguiente pulsación larga volvió a abrir los carretes.
3. Tras apagar y encender, la pulsación larga funcionó antes de abrir NOVA manualmente. El toque corto siguió abriendo Q.MENU. AF/AE y MENU/SET respondieron como de costumbre en la interfaz de Panasonic.
4. Tras volver a Off, el operador comprobó Q.MENU, un disparo RAW+JPEG, el aspecto de Classic Chrome al 80 %, la reproducción ampliada y el visor. Todo respondió con normalidad.

**Incidencia reproducida en Fn1.** Con **Mantener Fn1 → Recuperar ajuste de película**, se bajó temporalmente Classic Chrome al 60 % sin guardar. Al mantener Fn1 y soltar en directo, la intensidad volvió al 80 % con Live LUT apagada. Un toque corto posterior abrió el selector de filtros de Panasonic. Tras dejar el atajo en Off, Panasonic indicaba Post Focus y el toque corto abrió Post Focus. Al reactivar el atajo, el primer toque corto volvió a abrir los filtros incluso sin una pulsación larga previa. Se dejó el atajo en Off.

**Protección desde [0e07e0e](https://github.com/lpla/nova/commit/0e07e0ed3b4701f0c27576716b483fe51eb6971d).** En 1.3 y en los simuladores la fila de Fn1 es de solo lectura y muestra Off. Un valor antiguo de `hold_fn1` se ignora al cargar y queda a cero en el siguiente guardado. La pausa en portada y la estrella en los selectores siguen usando Fn1. El perfil 1.2 conserva el control anterior. El emulador comprueba que las muestras originales de Fn1 pasan intactas y que Fn2 puede recuperar el ajuste. Se desconoce por qué Panasonic interpretó la pulsación reconstruida como otra función.

**Comprobación de la protección en la GX80 1.3.** Con el [diagnóstico de 629.536 bytes](https://github.com/lpla/nova/commit/0269469e2c9f7e187884bc36840041960a9003a1), **Mantener Fn1** permaneció en Off con el aviso de la versión. Fn2 estaba en Off. Un toque breve de Fn1 en directo abrió Post Focus una sola vez. En la portada clásica, Fn1 permitió pausar y restaurar Classic Chrome al 80 %. El toque en directo volvió a abrir solo Post Focus, tanto al cerrar la portada como después de reiniciar antes de abrir NOVA. Se salió con medio disparo sin activar Post Focus. El disparo normal, la ampliación y el retorno al visor funcionaron. La prueba cubre la asignación nativa Post Focus con apertura de NOVA mediante MENU/SET.

**Cómo quitar un filtro como Expressive.** En P o A, pulsa MENU/SET brevemente y elige **Rec → Ajustes de filtro → Efecto de filtro → OFF**. En inglés es **Rec → Filter Settings → Filter Effect → OFF**. Esto retiró el efecto en la GX80. Para desactivar también el atajo largo, vuelve a NOVA y pon **Mantener Fn1** en Off. Son controles independientes. [Manual de Panasonic, pág. 190](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideENG.pdf#page=190).

La [prueba del lector de teclas](../../developer/host/test_shortcuts_payload.py) ejecuta el componente ARM con entradas simuladas. Cubre la cancelación a ambos lados del umbral de 55 lecturas, los dos órdenes al soltar los botones y la interrupción del toque corto al entrar en un submenú. Falta medir el retardo real y probar las otras asignaciones y S9 en la cámara. Las señales de Fn3/Fn4 en el simulador son ficticias.

## 28 · Indicador en pantalla y visor

Activa el indicador de estado en directo y **Interfaz → Indicador compacto**. La película se muestra en el color de acento y la LUT en blanco. La separación se calcula con el ancho real de los textos. Los nombres largos se acortan por separado. A la derecha aparecen hasta tres barras de batería, un contorno naranja cuando está vacía y nada si la lectura es desconocida.

![Portra 400, Bleach bypass y dos barras en el emulador ARM](compact-colour.png)

El diseño reutiliza los 176 × 28 píxeles existentes. Respeta los mensajes temporales, Synchro Scan y el indicador de pausa. Con ajuste de tono activo o el límite de grabación desactivado se conserva la indicación clásica. El emulador verifica que cambiar el indicador mantiene la misma tabla de color y que desactivarlo también oculta la pausa persistente. El aviso transitorio de la acción se mantiene.

**Con la escala del visor apagada, usa la pantalla trasera para las guías de NOVA.** En el visor de la GX80 probada, las líneas de 2.39:1 y el área segura del 90 % quedan dentro de una ventana pequeña y no coinciden con la imagen. Si trabajas con el visor, deja **Overlays → Frame guide** y **Safe area** en **Off**. El texto y la batería siguen siendo legibles.

### Pruebas en una GX80 con firmware 1.3

| Comprobación | Resultado comunicado por el operador |
| --- | --- |
| Classic Chrome al 80 %, sin LUT | Nombre amarillo y tres barras. Cambia la posición aparente al pasar al visor, sin tapar la información de Panasonic. |
| Reproducción y ampliación | Desaparece el indicador. Al volver al directo se ve una sola copia limpia en pantalla y visor. |
| DISP con y sin datos | Una sola etiqueta legible en ambas vistas con imagen, tanto en LCD como en el visor. |
| Classic Chrome con Bleach bypass | Se leen «Classic Chr…» en amarillo y «Bleach byp…» en blanco, con la batería a la derecha. |
| Retirada de guías y de la LUT, indicador de estado apagado | Ni líneas ni etiqueta en ninguna de las dos pantallas. |
| Recuperación de los ajustes originales | Con **Status chip in live view** en **On** e **Indicador compacto** en **Off**, vuelve «Doc Chrome». Sigue activa Classic Chrome al 80 % sin LUT. |

Esta tanda utilizó fotos anteriores para comprobar la reproducción. No se hicieron disparos nuevos. Confirmar una LUT puede moverla al primer puesto de Recientes.

### Menú reducido y guías desalineadas en el visor

La [incidencia #55](https://github.com/frxncyyy/nova/issues/55) incluye [otra confirmación en una GX80 1.3 con S9](https://github.com/frxncyyy/nova/issues/55#issuecomment-7890689846). En la unidad probada también afecta a la portada clásica. El operador recuerda el síntoma desde el principio de las pruebas. Las comprobaciones anteriores de recuperación del visor verificaban la vuelta al directo.

1. En directo de foto, abre NOVA manteniendo MENU/SET en el LCD. Acerca el ojo al visor con el menú abierto. La portada completa, incluida la × y la ayuda inferior, queda en la esquina superior izquierda. Fuera se ve el directo.
2. Retira el ojo. La portada vuelve a ocupar toda la pantalla trasera. Cierra con medio disparo, suelta y abre NOVA directamente en el visor. Se repite la ventana pequeña.
3. Repite con el indicador compacto apagado. El resultado es el mismo. En esta unidad, al abrir el menú de Panasonic con un toque breve, este ocupa todo el visor.
4. Sin disparar, compara **Frame guide → 2.39:1** y **Safe area → 90% (action)** en ambos destinos. Comprueba el encuadre y retira ambas opciones al terminar.

**Comparación de los dos estilos de visor en la GX80 1.3.** Con el formato de foto en 4:3 y el diagnóstico de 629.536 bytes, cambiar **Personalizar → Estilo vis. LVF** en Panasonic no resolvió el problema. Esa opción modifica la presentación de la imagen en el visor. **Estilo de monitor** controla el LCD y se dejó intacto. [Manual de la GX80, p. 48](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideSPA.pdf#page=48).

| Prueba | Observación en el visor |
| --- | --- |
| Segunda opción original, con el mismo icono que el monitor | A ojo, la portada ocupaba algo más de la mitad del ancho y del alto, pegada al borde superior izquierdo. |
| Primera opción | Panasonic redujo la imagen. El operador no apreció cambios en el tamaño ni en la posición de la portada de NOVA. |
| Solo área segura al 90 %, sin guía de formato | El marco se desplazó hacia arriba a la izquierda. Al volver a la segunda opción creció el directo y el marco siguió desplazado. |
| Área segura en Off | Las líneas desaparecieron de ambas pantallas. |

Para repetir la comparación, anota primero el estilo de visor y el formato de foto. Mantén el mismo encuadre. Compara la portada con todo el visor y el marco con el área de imagen de Panasonic. Restaura el estilo y las guías al terminar. Las estimaciones visuales de esta prueba no bastan para fijar una escala en píxeles.

**Qué comprueba ARM.** La [prueba del programa enlazado](../../developer/host/test_hud_payload.py) verifica los píxeles de los textos y la batería, los límites del búfer, el cambio de vista y un obstáculo táctil simulado. Para 4:3, 3:2, 16:9 y 1:1 también comprueba los límites del área segura del 90 % en el LCD, su retirada, su recuperación al alternar ambos estilos de visor y la vuelta al LCD. Desde `developer/`, para los perfiles de CI, ejecuta estas órdenes.

```sh
python3 host/test_hud_payload.py out/gx80-fw13/first
python3 host/test_hud_payload.py out/gx80-fw13/ram-a
```

En el diagnóstico anterior a la corrección, [el menú](../../developer/src/fw.c) entrega bandas a [g_present](../../developer/src/gfx.c) sobre una superficie lógica de 720 × 480. En una imagen 4:3 simulada, [las guías](../../developer/src/ovl.c) pidieron los mismos 20 segmentos de encuadre y 16 de área segura al alternar LCD y visor. El emulador no reproduce cómo Panasonic proyecta esa superficie. La distancia en memoria entre filas por sí sola no indica el ancho visible.

### Escala experimental en 1.3

Desde el LCD, activa **Interfaz → Escala del visor** para el arranque actual. La [guía del visor](finder.es.md) explica qué estilos admiten las guías, cómo comprobar la recuperación tras el cambio de pantalla y cómo repetir las pruebas ARM. En una GX80 1.3 la portada clásica se centró al acercar el ojo y volvió a ocupar el LCD completo al retirarlo. También funcionaron la apertura directamente en el visor, la navegación por Herramientas y el cierre con medio disparo.

Con la imagen 4:3 grande, el operador confirmó el centrado del marco al 90 % y las guías de 2.39:1. DISP recuperó los tramos ocultos por los iconos de Panasonic. Con el ajuste posterior de «Doc Chrome», el indicador quedó fuera del marco y siguió legible en ambas pantallas. Los tres cierres de esa tanda duraron como máximo 70 ms. En la primera versión con escala hubo una recuperación por espera agotada, aún sin causa confirmada.

## 27 · Reproducción JPEG y receta para XMP

### Imagen principal a 1×

**Interfaz → Reproducción de alta calidad** es experimental y se apaga al reiniciar. La [PR 51 de s3rcc](https://github.com/frxncyyy/nova/pull/51) describe una prueba en GX85 1.3. Esta adaptación para GX80 1.3 solicita la imagen principal para el patrón MPF de dos imágenes reconocido por el lector. El JPEG guardado conserva su resolución original. La apertura puede tardar más.

**Para revisar fotos con rapidez conviene dejarla en Off.** En una GX80 1.3 el operador notó una ligera demora al cambiar de foto con la opción activa. La velocidad habitual volvió al desactivarla sin reiniciar. La posible mejora de nitidez a 1× fue demasiado sutil para confirmarla a simple vista.

| Prueba en la pantalla trasera | Resultado en esa cámara |
| --- | --- |
| Off, una foto horizontal y otra vertical | Referencia de reproducción, orientación y navegación correctas. |
| On, mismas fotos a 1× | Orientación correcta y algo más de espera al avanzar. |
| On, de 1× a 4× y vuelta a 1× | Se pudo desplazar el área ampliada y recuperar la imagen completa en ambas orientaciones. |
| On, cuadrícula y vuelta a una foto | Se abrió la foto elegida, sin restos de la anterior ni pérdida de respuesta. |
| Off, sin reiniciar | Se recuperó la rapidez inicial. La ampliación y las miniaturas siguieron funcionando. |
| On de nuevo, una toma RAW+JPEG | La imagen recién hecha se reprodujo bien a 1×, a 4× y al volver a 1×. |
| Apagado con la opción activa | Al encender de nuevo, el operador comprobó que la opción había vuelto a Off. |

Para repetir la prueba, cambia la opción en directo, sin grabar, sin USB y con la escritura terminada. Usa siempre las mismas fotos. En reproducción, gira el dial trasero a la derecha para ampliar y a la izquierda para reducir. Desde 1×, un paso más a la izquierda abre las miniaturas. Elige otra foto con las flechas y pulsa MENU/SET brevemente. Consulta el [manual de la GX80, páginas 182 y 183](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideSPA.pdf#page=182). Detente ante un aviso, bloqueo o pantalla negra persistente.

La [prueba ARM del lector](../../developer/host/test_playback_payload.py) verifica la selección del marcador, el rechazo de datos truncados o ajenos, la inhibición en vídeo y la restauración. La lectura de Panasonic está simulada. Las observaciones en la cámara son cualitativas. No se cronometró la decodificación ni se identificó qué imagen eligió el lector en cada archivo.

### Guardar la receta de una foto

**Comprueba el número de la foto en PLAY antes de guardar.** En el diagnóstico de fotografía anterior a [0269469](https://github.com/lpla/nova/commit/0269469e2c9f7e187884bc36840041960a9003a1), dos tomas RAW+JPEG sueltas en una GX80 1.3 dieron el número de la foto siguiente. No confirmes una receta con esa versión. Si ya guardaste una, contrasta el número con la escena original. Después de otro disparo puede existir un JPEG cuyo nombre coincida con la nota y que corresponda a otra foto. El exportador no puede detectar ese caso. La actualización conserva las notas anteriores y no las renumera.

El contador observado antes del disparo ya indicaba el número que iba a recibir el JPEG. La corrección usa ese valor para la receta. El avance de una unidad después de disparar sirve para comprobar que solo hubo una toma. La [prueba del componente ARM](../../developer/host/test_photo_note_payload.py) reproduce las dos secuencias, comprueba la cancelación y verifica que no se sustituya una receta si el contador cambia antes de confirmar. En el primer disparo marcado con el diagnóstico corregido, el número de PLAY coincidió con el que mostraban ambas filas de NOVA.

**Guardado y recuperación en la GX80.** Tras confirmar y cerrar el menú, el estado de ajustes mostró «Saved 16s ago». La fila «Keep photo recipe» volvió a Off. La fila «Clear photo recipe» mostraba el identificador de la receta guardada. Para consultarlo basta con leer ese valor. La receta se conservó al apagar, encender y cancelar la marca de otra toma.

1. Deja el guardado normal en CFG y usa disparo simple con el color activo. La reproducción de alta calidad puede quedarse apagada. En **Herramientas → Receta de foto** pulsa **Marcar próxima foto**. Cierra, haz una sola foto en menos de un minuto y espera al fin de la escritura y al menos cuatro segundos. Para cancelar, pulsa otra vez **Marcar próxima foto**. Se comprobó la cancelación antes de disparar en la GX80.
2. Compara el número de carpeta y archivo en reproducción con **Guardar receta de foto**. Por ejemplo, `101-0100` corresponde a `P1010100`. Ante cualquier diferencia, cancela la marca. Si coinciden y quieres guardar, pulsa SET en **Guardar receta de foto**, confirma y cierra NOVA. Espera a que termine el guardado. Solo se conserva una nota en `NOVA.CFG`. Guardar otra reemplaza la anterior. **Borrar receta de foto** la elimina.
3. Si no se vio el contacto de disparo, cambió la tarjeta, el contador saltó más de uno, cambió la carpeta, se alcanzó el límite de numeración o se inició otra toma, no se puede confirmar. No utilices ráfaga, 4K ni horquillado. La cámara no abre imágenes para identificar la escena.
4. Apaga, espera al indicador y copia al Mac el CFG y el JPEG correspondiente. Sobre esas copias, desde `developer/`, sustituye el número por el que confirmaste.

```sh
python3 tools/photo_xmp.py NOVA.CFG P1010100.JPG
```

Se crea `P1010100.JPG.xmp`, separado del posible `P1010100.XMP` del RAW. El programa comprueba nombre, firma JPEG y suma de control de la nota. No sobrescribe archivos. Incluye película, índice de variante desde cero, intensidad, LUT, opacidad, tipo y nivel solicitado de grano y si esperaba activación. Las etiquetas de película y LUT también aparecen como palabras clave.

**Cómo interpretar el XMP.** Si `LUT` está vacío, no hay una LUT activa aunque `Opacity` conserve un porcentaje. Si `GrainPending` vale `True`, NOVA aún no había activado el grano de foto en esa sesión. `GrainRequested` indica el nivel solicitado. Para evitar que se active después al cargar una película, selecciona **Ajuste fino → Grano (fotos) → Off**. La receta describe los controles al disparar y no contiene la tabla de color. La lectura de los campos y la aplicación de un aspecto equivalente dependen del programa de revelado.

Para revisar las etiquetas en un ordenador con ExifTool, ejecuta la siguiente orden sobre la copia local.

```sh
exiftool -u -G1 -s -XMP:All P1010100.JPG.xmp
```
