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
