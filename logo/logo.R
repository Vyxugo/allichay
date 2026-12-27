# Logo de Allichay hecho con huito, con la misma plantilla que Tarpuy y Yupana.
# Desde la carpeta del proyecto, con logo/persona.png ya exportado de logo/persona.svg:  Rscript logo/logo.R
library(huito)

fuente <- "Permanent Marker"
huito_fonts(fuente)

letras <- strsplit("ALLICHAY", "")[[1]]
colores <- c("#505456", "#00a859", "#f58634", "#4774b9", "#a5518c", "#d8232a", "#505456", "#00a859")
x <- c(1.14, 1.56, 1.94, 2.25, 2.61, 3.06, 3.51, 3.92)

label <- label_layout(size = c(5.08, 5.08), border_color = NA, border_width = 0
                      , background = "#ffe701") %>%
  include_image(value = "logo/persona.png", size = c(2.56, 2.53), position = c(2.4, 2.02))

for (i in seq_along(letras)) {
  label <- label %>%
    include_text(value = letras[i], size = 17, position = c(x[i], 3.6)
                 , color = colores[i], font = fuente)
}

label <- label %>%
  include_shape(size = 5.08, border_width = 3, border_color = "#505456"
                , position = c(2.54, 2.54), panel_color = "pink") %>%
  include_text(value = "inkaverse.com", size = 6, position = c(3.6, 0.75), angle = 30
               , color = "white", font = fuente)

pdf <- label %>% label_print(filename = tempfile(), margin = 0, paper = c(5.5, 5.5), mode = "complete")

pdf %>%
  magick::image_read_pdf() %>%
  magick::image_crop(geometry = "600x600+40") %>%
  magick::image_crop(geometry = "560x600-40") %>%
  magick::image_transparent("pink") %>%
  magick::image_write("logo/allichay.png")
