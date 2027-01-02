# Antes de una sesión importante con la GX80

[English](shooting.md) · [Guía del laboratorio](README.es.md) · [Monitor de RAM](ram.es.md)

**Esta rama sigue en pruebas.** Para un trabajo irrepetible usa la configuración que ya hayas probado en esa cámara. Reserva la versión de laboratorio para un ensayo con fotos prescindibles. Si necesitas el color exacto en JPEG, conserva también los RAW y revisa una foto de control tras cada encendido.

## Qué se ha probado

La marca `FL_EXP` de [las páginas del menú](../../developer/src/pages.c) abarca más opciones que los avisos del [README de NOVA](../../README.md). La mantenemos. Estas comprobaciones cubren el estado que gestiona NOVA y las solicitudes al firmware. Los simuladores usan periféricos de prueba y carecen del procesador de imagen de la GX80.

| Función | Comprobación reproducible | Falta comprobar en la cámara |
| --- | --- | --- |
| Favoritos y Recientes de película y LUT | Marcar, aplicar, comparar A/B, cancelar con medio disparo y reiniciar conserva las listas correctas. Una prueba cancelada no entra en Recientes. | Que el JPEG del primer disparo lleve el color esperado. |
| Selector compacto y edición de película | Al salir de la vista previa con la tarjeta ocupada se recuperan película, variante, intensidad, balance de blancos, grano, textura y suma de la tabla anterior. | Color real, latencia y respuesta al disparo en una ráfaga. |
| Grano de fotos | Se distinguen el nivel guardado y las peticiones de activar los dos pasos del efecto. Se prueban encendido, cambio, desactivación y dos rechazos simulados. | Repetibilidad en ráfagas con distintas ópticas y escenas, incluidos los tiempos de enfoque y procesado. |
| Textura de vídeo y directo | Se comprueba su valor por separado del tipo de grano de foto. | Imagen en directo, vídeo grabado y temperatura. |
| Guardado redundante opcional | Con el disparador pulsado, grabación o tarjeta ocupada, el cambio queda pendiente. Una escritura parcial simulada detiene los reintentos tras tres fallos. El reintento manual respeta el disparador y la copia validada vuelve a cargar. | Tiempos y comportamiento de la SD real. No fuerces cortes físicos. |
| Recetas por objetivo | Dos objetivos simulados a 25 mm conservan identidades distintas. La película automática con una LUT confirmada se recupera al reiniciar. | Siete comprobaciones del panel. [D13 en segundo plano](lens.es.md#resultados-de-fondo-en-la-gx80) terminó con 101 y 15 lecturas válidas y cero rechazos. El cambio de color automático sigue desactivado. |
| [Controles de fotografía](photo.es.md) | En una GX80 se comprobó la pausa de Portra, la recuperación del 60 % y el 80 % en dos películas, el primer JPEG tras reiniciar, la cancelación con medio disparo y el atajo de Fn2. Con la protección de Fn1, el toque abrió Post Focus incluso tras pausar y restaurar el color y después de reiniciar. | En versiones anteriores deja el atajo de Fn1 en Off. Queda probar la pausa con una LUT superpuesta y los demás ajustes y atajos. |
| [Indicador compacto y visor](photo.es.md#28--indicador-en-pantalla-y-visor) | La película, la LUT y la batería se leen en ambas pantallas. Se comprobó la limpieza al reproducir, ampliar, alternar DISP y desactivar el indicador. | La [escala experimental del visor](finder.es.md) centró la portada en una GX80 1.3. Verifica las guías en tu formato antes de usarlas. En el estilo reducido se ocultan al activar la escala. |
| [Reproducción de alta calidad](photo.es.md#imagen-principal-a-1) | En una GX80 funcionaron la orientación, la ampliación a 4× y las miniaturas. La ligera demora al cambiar de foto desapareció al volver a Off. | Para revisar fotos con rapidez, deja la opción en Off. Queda medir la nitidez a 1× y los tiempos de carga. |
| [Receta de foto para XMP](photo.es.md#guardar-la-receta-de-una-foto) | Corregido el desfase de una foto en disparo simple RAW+JPEG. Coincidieron PLAY y NOVA. La receta se conservó al reiniciar y cancelar la toma siguiente. | Verificar siempre el número antes de confirmar. Faltan otras modalidades de archivo y cambios de carpeta en cámara. |
| Webcam y monitor | Se ensayan asignaciones, fases de color, errores y cancelación. Las [mediciones USB](ram.es.md) de `b5c3f6c` incluyen una comparación breve completa, una desconexión y dos saltos de secuencia en tandas distintas. En df9cc3b hubo un salto, parada confirmada y disparo posterior correcto. La [recuperación forzada](restoration.es.md) solo se ha probado en ARM emulado. | Aislar el fallo del enlace y completar una transferencia prolongada. Quedan fuera el HUD, Open Gate, 4K de mayor bitrate y combinaciones de vídeo. |

### Monocromo de Lumix

**Solo probado en software.** La [incidencia #14](https://github.com/frxncyyy/nova/issues/14) describe estilos que no se aplican en una GX85. [MajorTon23](https://github.com/frxncyyy/nova/issues/14#issuecomment-7666610497) observó una dominante azul al quitar la saturación y propuso una LUT de luminancia. El cambio se limita a **Monochrome** y **L.Monochrome** de los carretes de NOVA. Se mantienen la selección de estilo nativo de Panasonic, L.Monochrome D, las demás películas con LUT, Cinelike, HLG y Like709.

Las dos entradas originales usaban su curva y la familia de color Estándar. En el ARM de `dba66b2` ninguna de las dos activaba una tabla monocroma. Al mezclar la tabla neutra del paquete original con la identidad al 80 % quedaron 720 de 729 nodos con crominancia distinta de la neutra. Al 100 % quedaron cero. Los recuentos corresponden a nodos de la tabla y no permiten predecir cuántos píxeles de una foto conservarían color.

Con **Color del look** activado e **Intensidad** superior a cero, `f930887` mantiene la mezcla de la curva y genera una tabla neutra en el espacio de composición existente. Los 729 nodos conservan su luminancia y usan Cb = Cr = 32 en seis bits. La tabla coincide byte a byte con el registro 9 del paquete local de NOVA 1.0.0 y se genera sin leer la tarjeta. Al 0 % o con Color del look desactivado se retira la tabla neutra. Una Live LUT con base de cámara se aplica después y puede añadir un virado. La base V-Log sigue teniendo prioridad.

La [prueba ARM](../../developer/host/test_mono_payload.py) comprueba la tabla y la salida empaquetada al 1, 10, 50, 80, 90 y 100 %, incluido el último nodo, y ensaya la desactivación, el cambio de estilo y el virado. Las [pruebas de menú](../../developer/host/test_shooting.py) cubren A/B, cancelación y reinicio. Desde `developer/`, tras [compilar](README.es.md) ambos perfiles, ejecuta estas órdenes. Si añades al final la ruta del ZIP local de NOVA 1.0.0 también se comprueba la tabla de referencia.

```sh
python3 host/test_mono_payload.py out/gx80-fw13/first
python3 host/test_mono_payload.py out/gx80-fw13/ram-a
```

**Prueba física pendiente.** Elige una escena fija con colores vivos y un objeto blanco o gris. En P usa un estilo de cámara en color, disparo simple RAW+JPEG, sin USB, Live LUT, grano ni textura de vídeo. Haz una referencia en color. Activa Color del look y prueba Monochrome al 80 % y al 100 %, después L.Monochrome al 80 % y al 100 %. Espera a que termine cada escritura. Comprueba por separado directo, visor y JPEG ampliado por si queda color o aparece una dominante. Al 0 % comprueba que vuelva el color. Recupera los ajustes iniciales. Detente ante cualquier aviso. El nombre del estilo nativo de la cámara puede seguir igual.

### Ensayo físico del perfil de diagnóstico b5c3f6c

En una GX80 con firmware 1.3, el operador confirmó la captura y reproducción ampliada de una referencia y una serie corta en RAW+JPEG sin efectos. También pudo marcar una película, cargarla y cancelar con medio disparo la previsualización de otra. Los dos JPEG, antes y después de cancelar, coincidieron visualmente en reproducción. Con la película y una LUT aplicadas, el operador confirmó la comparación A/B y comprobó que la toma inicial y tres posteriores a la cancelación conservaban el efecto. La revisión se hizo en la cámara.

### Ensayo físico del perfil de diagnóstico df9cc3b

El mismo operador repitió la prueba de color guardado descrita más abajo con Portra 400 al 60 % y Bleach bypass al 80 %. El primer JPEG tras reiniciar, antes de abrir NOVA, coincidió visualmente con la referencia. Los dos porcentajes, las estrellas y los historiales eran correctos tras cancelar ambas previsualizaciones. También funcionaron pantalla, visor, controles y disparo después de la [tanda USB cronometrada](ram.es.md). Es una unidad y una combinación concreta. Quedan la integridad y el revelado de los RAW en el ordenador, la medida de la latencia y la repetición con el perfil normal.

En las tomas sueltas con Portra al 60 %, sin Live LUT ni textura de vídeo, el operador observó enfoque normal, grano visible en Lumix Bajo y más espera después del disparo. Se trata de observaciones visuales sin cronómetro.

El operador también informó de que la ráfaga corta parecía funcionar. Es una comprobación visual. No se han revisado de forma independiente los JPEG, los tiempos ni el número de archivos.

### Por qué al cambiar el grano aparecía «29:59 limit restored»

En df9cc3b el operador vio el aviso repetidamente al ajustar el grano. La [función original del menú](https://github.com/frxncyyy/nova/blob/a9cc1b0e83dbb9e46ed2e8461c1ce703b6fa3fb1/developer/src/pages.c) mostraba siempre el último mensaje de estado compartido. Al aplicar el límite de vídeo durante el arranque podía quedar ese texto. Un cambio correcto de grano no generaba mensaje y el menú repetía el anterior. También podía repetir un aviso de grano al reintentar con éxito.

[8554119](https://github.com/lpla/nova/commit/8554119e813dd8fd2f625f4ca28ed5cd9daf5ef5) solo muestra un mensaje si el cambio actual genera un aviso. Siguen apareciendo los avisos si el grano queda desactivado o si falla Lumix y se usa Rough. Se conservan el funcionamiento del límite de grabación y el procesado de la imagen. Puedes comprobarlo sin tocar ningún ajuste de vídeo.

Tres pruebas adicionales del componente enlazado observan los mensajes enviados por el menú y su duración. Reproducen el mensaje del arranque, prueban ambos estados del límite de vídeo y comprueban los errores y el reintento. Las tres fallaban en las dos imágenes anteriores de 1.3 y pasan en ambas imágenes corregidas. Las funciones de firmware son simuladas. El estado del límite y el número de escrituras se comprueban por separado. En la cámara, deja el vídeo como está, cambia tipo y nivel de grano y vuelve a Off. Un ajuste correcto solo debe cambiar la fila seleccionada.

### Ensayo físico del perfil de diagnóstico 8554119

En una GX80 con firmware 1.3, el operador arrancó en P sin USB y abrió Ajuste fino. Con el grano apagado, pasó de Lumix a Rough y volvió a Lumix. Después cambió el nivel de Off a Bajo y volvió a Off. Los valores cambiaron sin avisos y la foto posterior salió bien. El ajuste de vídeo se dejó intacto. Los dos avisos de incompatibilidad se comprobaron solo en el emulador.

Como contraste para la [incidencia de grano de upstream](https://github.com/frxncyyy/nova/issues/77), el operador hizo tres tomas sueltas de la misma escena con la misma película, sin Live LUT ni textura. Comparó Off, Rough Estándar y Lumix Estándar. Solo notó más espera con Lumix, después de disparar. No percibió una diferencia al enfocar. Es una observación sin cronómetro, con una toma por ajuste. Quedan por medir la duración, la nitidez y la repetibilidad en ráfaga.

### Tres precauciones con el grano

1. **El ajuste puede estar guardado y el efecto inactivo.** Al arrancar, [NOVA](../../developer/src/feat.c) deja el grano inactivo hasta que confirmas manualmente una película o activas el grano. Si ves **Inactivo (SET)**, pulsa SET en Grano (fotos) y confirma el nivel con SET. En versiones anteriores, cambia el nivel de Off al deseado. Comprueba el JPEG ampliado. El directo no sirve para ver este efecto.
2. Si el firmware rechaza el primer paso se desactiva el grano. Si rechaza solo el paso Lumix puede quedar **Rough**. Se prueban ambos avisos con errores simulados. Ante cualquier aviso de incompatibilidad desactiva el efecto y revisa una toma. No hemos observado esos rechazos en una GX80 física durante estas pruebas.
3. **Una cola de fotos puede cambiar el grano dentro de una serie.** [La rutina](../../developer/src/g9grain.c) decide en la primera banda de cada pase. Si detecta cola, conserva Rough hasta que transcurran al menos 1.500 ms de inactividad desde la última banda procesada. La ayuda del menú simplifica este intervalo al asociarlo a la separación entre disparos. Si la uniformidad importa, revisa cada JPEG.

En el emulador se probó la misma serie con Lumix Bajo, Estándar y Alto. Dos fotos separadas por 200 ms sin cola usaron Lumix. Cuando se acumularon peticiones, ambas bandas de la tercera foto conservaron Rough. La cuarta, 1.499 ms después de la última banda, también conservó Rough. La quinta volvió a Lumix tras otros 1.500 ms de inactividad. Son tiempos simulados.

El diagnóstico permite consultar los últimos 16 pases en **Herramientas → [Tiempos de grano](grain-timing.es.md)**. En la GX80 con RAW+JPEG observamos dos filas Lumix Bajo. Comprueba con un solo disparo cuántos pases se generan antes de atribuir un cambio a una foto de una ráfaga. No se pueden recuperar datos de ráfagas anteriores a la actualización.

Cinco de las [ocho pruebas ARM](../../developer/host/test_grain_payload.py) usan bandas sintéticas de 32 × 4. Verifican las escrituras de luminancia y crominancia, las solicitudes de prioridad, la decisión en dos bandas de una misma foto, las peticiones en cola, el límite de 1.499 y 1.500 ms y los casos que conservan el resultado original. Se sustituye el efecto nativo por datos de control. Quedan fuera la velocidad de enfoque, el tiempo de guardado y el aspecto real. Desde `developer/`, con los nombres de salida de la [guía de recuperación para 1.3](restoration.es.md), ejecuta estas comprobaciones.

```sh
python3 host/test_grain_payload.py out/gx80-fw13/restore-normal
python3 host/test_grain_payload.py out/gx80-fw13/restore-ram
```

## Repetir las pruebas

Con el entorno [nativo y ARM](README.es.md#simulador-arm) preparado, ejecuta desde la raíz del repositorio en una terminal nueva. Cada caso usa archivos privados de prueba. No hace falta conectar la cámara.

```sh
cd developer
make CC=clang all out/arm-lab.bin out/ram-sim
python3 host/test_shooting.py
NOVA_TEST_ARM=1 python3 host/test_shooting.py
LAB_BIN=out/ram-sim python3 host/test_shooting.py
```

Los [diez casos](../../developer/host/test_shooting.py) también forman parte de `make test`, `make unicorn` y `make sanitize`. `H` entrega un evento al menú. `:half`, `:full` y `:up` simulan contactos mantenidos y su liberación. `r1` y `r0` cambian el estado de grabación. Las pruebas no accionan un obturador ni generan fotos. El catálogo sintético permite probar la lógica sin distribuir tablas de NOVA.

### Cómo contrastar los ensayos del simulador

- **Color guardado.** Con una escena fija, marca con estrella y aplica Portra 400 al 60 % de intensidad y Bleach bypass al 80 % de opacidad. Anota el orden de los dos historiales y toma una foto de referencia. Previsualiza False colour con DISP, pasa a Ver A y cancela con medio disparo. Suelta el disparador. Previsualiza Classic Chrome y cancela igual. Cierra NOVA, espera al fin de las escrituras y apaga normalmente. Al encender, toma la primera foto antes de abrir NOVA. Compara los JPEG y revisa ambas estrellas, los dos historiales y los porcentajes. Una previsualización no debe añadir ni reordenar entradas. El simulador comprueba la tabla de color compuesta. El JPEG requiere una cámara.
- **Grano.** Con textura de vídeo desactivada, el simulador mantiene el disparador pulsado con la tarjeta ocupada y el grano apagado, Lumix o Rough. Las etapas solicitadas se mantienen y no se inician nuevas escrituras de configuración. Tras reiniciar vuelve el valor guardado con las etapas inactivas. En la cámara conviene cronometrar el enfoque y examinar en especial el segundo JPEG de cada ráfaga corta. El contacto simulado no mide el AF ni reproduce el trabajo del sensor.
- **Identidad del objetivo.** El zoom simulado a 25 mm, la retirada, una óptica sin asignar y el fijo en C conservan la película del zoom. Al pasar a A se aplica la receta del fijo. En la GX80 1.3, D13 solo observa y hay que comprobar que recupera el 4/4 tras disparar.

## Ensayo en una cámara de pruebas

Anota versión, perfil, objetivo y focal, ajustes de exposición y balance de blancos, tarjeta, batería y cualquier aviso. Utiliza una escena quieta e iluminada, sin USB, webcam, Wi-Fi ni HDMI. Con una SD respaldada y espacio suficiente, mantén los mismos ajustes y usa RAW+JPEG. Haz un bloque cada vez.

1. **Referencia.** Sin efectos de NOVA, haz tres fotos sueltas y una ráfaga corta. Espera al fin de la escritura. Revisa número de archivos, reproducción y ampliación.
2. **Biblioteca.** Marca una película y una LUT. Prueba primero solo la película, después solo la LUT y finalmente las dos. En cada caso confirma con SET y haz una foto. Previsualiza otra opción, alterna A/B y cancela con medio disparo. Suelta, espera al directo y repite la foto. Compara los dos JPEG. Comprueba que Recientes solo contiene elecciones confirmadas.
3. **Sesión y guardado.** Cierra el menú, deja que terminen las escrituras y apaga normalmente. Espera a que se apague el indicador. Repite el encendido y el bloque de referencia con la selección prevista. Revisa favoritos, históricos y color. Repite con las etiquetas compactas si la cámara entra en ese modo.
4. **Grano por separado.** Con textura apagada, compara apagado, un nivel bajo y apagado de nuevo. Amplía el mismo recorte de los JPEG. Repite tras apagar y volver a encender. Solo si el resultado es correcto, repite una ráfaga corta con la combinación que usarías.
5. **Comprobación en el ordenador.** Cuenta y abre cada pareja RAW+JPEG, incluye los extremos de cada ráfaga y contrasta el primer JPEG tras cada cambio con el esperado. Si todo coincide, repite en otro arranque con cada objetivo que vayas a utilizar. Reserva vídeo y webcam para otra sesión.

**Detén el ensayo** si falta un archivo, cambia el color inesperadamente, se pierde el control, la cámara deja de responder, se calienta de forma anormal o aparece un aviso de tarjeta o guardado. Espera al final de las escrituras antes de retirar la SD. Conserva los archivos, apunta la última secuencia y vuelve a la instalación habitual verificada. Un pase limpio solo respalda las combinaciones ensayadas.
