"""Shops never crawled: they refuse robots or automated collection (robots.txt, llms.txt, bot checks), or are not our products."""
import re

DENY = re.compile(r"sex-?shop|lovestore|erotic|juguetesex|placer|rappi|mercadolibre|amazon|farmatodo|drogueriasanjorge|fitia|exito\.com|carulla\.com|zapatoca|pricesmart|"
                  r"surtimax|superinter|recetas", re.I)
