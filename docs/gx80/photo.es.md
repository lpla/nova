# Fotografía en la GX80 1.3

[Guía del fork](README.es.md) · [Pruebas de disparo](shooting.es.md) · [Lectura de objetivos](lens.es.md)

Estas mejoras son de laboratorio. Las comprobaciones de D13 en una cámara corresponden al diagnóstico anterior a estas funciones. Mantén una copia de la configuración antes de cambiar de versión.

## 13 · Pausa del color

En la portada clásica de NOVA, pulsa **Fn1** para suspender la película y la LUT juntas. Cierra la portada y comprueba la indicación de pausa. Para volver, abre la portada y pulsa **Fn1** otra vez. En los selectores Fn1 sigue siendo la estrella. En S9, mantén MENU/SET para llegar a la portada clásica con la combinación de apertura predeterminada.

Se suspende también el procesado de tono, mezclador, grano y textura de NOVA. El estilo propio de Panasonic sigue activo. La selección, variante, opacidad, favoritos e historiales se conservan. Se bloquea la entrada a los selectores y al ajuste fino desde la portada hasta restaurar el color. La pausa solo dura esa sesión. Al reiniciar vuelven las selecciones guardadas y sigue vigente la protección de arranque del grano.

El atajo se inhibe durante grabación, webcam, previsualización, disparo o tarjeta ocupada. Si falla la preparación de una tabla al restaurar, conserva la pausa. El simulador prueba la tabla antes y después, el arranque en frío y los bloqueos. En cámara falta comparar tres JPEG de la misma escena con color, con pausa y tras restaurar. Espera al fin de las escrituras y comprueba el visor antes de continuar.

## 14 · Ajustes por película

1. Carga una película del catálogo con tabla propia. En **Ajuste fino** elige intensidad, variante, balance de blancos de la película, calidez, tinte y contraste. Al final de la lista pulsa **Guardar ajuste de película**. Al repetir la operación se actualiza solo esa película. Cierra NOVA y espera a que se guarden los ajustes.
2. Repite con otra película. Al seleccionarlas con SET se recupera el ajuste correspondiente. DISP previsualiza los ajustes guardados. Al cancelar o volver a A se recupera el estado anterior. Una película sin ajuste propio hereda los controles actuales y usa su variante principal.
3. **Recuperar ajuste de película** deshace cambios temporales. **Borrar ajuste de película** pide confirmación y mantiene el aspecto actual. Cada ajuste es independiente de las recetas por óptica y de la selección de Live LUT. Se conservan el nivel y tipo de grano globales. Con «Grano predeterminado» el resultado depende de la película. Las reglas anteriores de entrada V-Log siguen vigentes.

Hay hasta 16 películas con ajuste propio según el espacio del archivo de configuración. Se validan identidad, variante, límites y suma de control. Si cambia la tabla asociada a la variante, la selección puede rechazarse. Conserva una copia del CFG. La pantalla indica que el cambio está pendiente hasta que el guardado diferido lo escriba al cerrar. Una prueba útil es alternar Portra 400 al 60 % con variante 1 y Classic Chrome al 70 %, reiniciar, comparar A/B y revisar los dos primeros JPEG.

### Transferir solo los ajustes de película

Con el guardado doble desactivado y la cámara apagada, prepara en el Mac copias de los archivos ordinarios de origen y destino. Desde `developer/`, con Python 3.10 o posterior, ejecuta sobre esas copias

```sh
python3 tools/film_tuning.py origen.CFG peliculas.nft
python3 tools/film_tuning.py destino.CFG combinado.CFG --merge peliculas.nft
```

El programa crea un archivo nuevo, rechaza conflictos, exceso de capacidad y paquetes incompletos. No edita los originales, no incluye las LUT ni instala nada en la tarjeta. Usa el mismo catálogo en ambos equipos. Comprueba el resultado en una tarjeta virtual antes de cualquier cambio en una SD. La prueba automática reconstruye una segunda configuración y comprueba el color en ARM.

## 29 · Pulsaciones largas de Fn

En **Interfaz → Pulsaciones largas** elige la función de cada tecla. Puedes pausar y restaurar el color, entrar en Películas, Live LUT o Ajuste fino y recuperar el ajuste guardado de la película activa. Todas parten de Off. Si ya usas esa tecla para abrir NOVA o como Fn A/B, prevalece esa asignación.

* En directo, mantén la tecla sola unas 55 lecturas (aproximadamente 0,55 s) y suelta para actuar. Un toque corto llega a Panasonic al soltar, durante ocho lecturas. El retraso puede importar si usas una función de enfoque mantenido. En ese caso deja el atajo en Off. AF/AE queda fuera de esta función. El disparador interrumpe el gesto.
* Fn1 y Fn2 usan los códigos del port. Para Fn3 y Fn4 usa **Identificar Fn3** o **Identificar Fn4** en cada arranque. Pulsa y suelta dos veces la tecla indicada y confirma con SET. Anota el código mostrado para comprobarlo. Si la cámara no da dos lecturas independientes o la tecla figura como reservada, cancela con Fn2 y deja el atajo en Off. La elección de acción se guarda. El código leído solo vive en RAM.
* En S9, con el combo predeterminado, MENU corto abre S9 en la pantalla de toma normal y MENU largo abre la portada clásica. En un submenú de Panasonic, SET corto vuelve al fabricante. El paso temporal de S9 a una pantalla nativa descarta cualquier repetición pendiente.

El emulador prueba la frontera de 54/55 lecturas, la recuperación, los conflictos y el disparador. Las señales de Fn3/Fn4 son ficticias. En la GX80 comprueba primero las funciones cortas originales, luego una única asignación, MENU dentro y fuera de un submenú, AF/AE y una foto tras desactivar el atajo. Queda por medir el retardo real.

## 28 · Indicador en pantalla y visor

Activa el indicador de estado en directo y **Interfaz → Indicador compacto**. La película se muestra en el color de acento y la LUT en blanco. La separación se calcula con el ancho real de los textos. Los nombres largos se acortan por separado. A la derecha aparecen hasta tres barras de batería, un contorno naranja cuando está vacía y nada si la lectura es desconocida.

![Portra 400, Bleach bypass y dos barras en el emulador ARM](compact-colour.png)

El diseño reutiliza los 176 × 28 píxeles existentes. Respeta los mensajes temporales, Synchro Scan y el indicador de pausa. Con ajuste de tono activo o el límite de grabación desactivado se conserva la indicación clásica. El emulador verifica que cambiar el indicador mantiene la misma tabla de color y que desactivarlo también oculta la pausa persistente. El aviso transitorio de la acción se mantiene.

En cámara falta comprobar la posición en LCD y visor. Alterna LVF con una película sola y con película más LUT. Repite con las guías, área segura y los dos modos de información de Panasonic. Comprueba los bordes, la batería y que no queden restos al abrir el menú, reproducir una foto o apagar el indicador.

## 27 · Reproducción JPEG y receta para XMP

### Imagen principal a 1×

**Interfaz → Reproducción de alta calidad** es experimental y se apaga al reiniciar. La [PR 51 de s3rcc](https://github.com/frxncyyy/nova/pull/51) describe una prueba en GX85 1.3. Esta adaptación para GX80 1.3 solicita la imagen principal para el patrón MPF de dos imágenes reconocido por el lector. El JPEG guardado conserva su resolución original. La apertura puede tardar más.

Comprueba primero con la opción apagada una foto horizontal y otra vertical. Mira ambas a 1×, amplía a 4× y vuelve, abre las miniaturas y regresa. Activa la opción desde el modo de toma y repite con los mismos archivos. Compara orientación, detalle y tiempo hasta poder pasar de foto. Vuelve a Off y repite. Detente ante un aviso, bloqueo o pantalla negra. No uses grabación ni webcam en esta prueba.

El emulador ARM prueba el lector del programa enlazado, el rechazo de datos truncados o ajenos, la inhibición en vídeo y la restauración. El lector subyacente del fabricante está simulado. Faltan la decodificación real, la nitidez, la orientación y los tiempos físicos.

### Guardar la receta de una foto

La reproducción de alta calidad es independiente de esta función. La numeración se obtiene del mismo contador que usa el módulo de valoración. Su correspondencia con los archivos de esta GX80 aún requiere comprobación. **Verifica siempre el número en reproducción.**

1. Con guardado normal en CFG, color activo y disparo simple, elige película y LUT. En **Herramientas → Receta de foto** pulsa **Marcar próxima foto**. Cierra, haz una sola foto en menos de un minuto y espera al fin de la escritura y al menos cuatro segundos. La marca es temporal y se cancela pulsando otra vez.
2. Compara el número de la foto en reproducción con el mostrado junto a **Guardar receta de foto**. Si coinciden, confirma con SET y cierra NOVA. Espera al guardado verificado. Solo se conserva una nota en `NOVA.CFG`. Guardar otra reemplaza la anterior. **Borrar receta de foto** la elimina. No escribas la nota si el número, el nombre o la escena no cuadran.
3. Si no se vio el contacto de disparo, cambió la tarjeta, el contador saltó más de uno, cambió la carpeta, se alcanzó el límite de numeración o se inició otra toma, no se puede confirmar. No utilices ráfaga, 4K ni horquillado. La cámara no abre imágenes para identificar la escena.
4. Apaga, espera al indicador y copia al Mac el CFG y el JPEG correspondiente. Sobre esas copias, desde `developer/`, sustituye el número por el que confirmaste.

```sh
python3 tools/photo_xmp.py NOVA.CFG P1010101.JPG
```

Se crea `P1010101.JPG.xmp`, separado del posible `P1010101.XMP` del RAW. El programa comprueba nombre, firma JPEG y suma de control de la nota. No sobrescribe archivos. Incluye película, índice de variante desde cero, intensidad, LUT, opacidad, tipo y nivel solicitado de grano y si esperaba activación. La nota describe los controles en el disparo. No acredita el grano aplicado por el procesador. Las etiquetas de película y LUT también aparecen como palabras clave. El reconocimiento de este nombre de archivo y del espacio de nombres propio depende del programa de revelado.
