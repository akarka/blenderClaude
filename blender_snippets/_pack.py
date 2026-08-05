"""Param Runner snippet paketi — dolap hattı.

`_` ile başladığı için snippet olarak taranmaz; yalnız paket metadata'sı okunur.

`sys_path`, eklentinin bu projeyi GÖRMESİNİ sağlar. Param Runner jeneriktir ve
`blender_cabinet_kit`'i bilmez; bağ yalnızca buradan kurulur, tek yönlüdür.

Yol elle yazılmaz, bu dosyadan türetilir: repo taşınırsa/klonlanırsa paket
çalışmaya devam etsin (mutlak yol yazılsaydı sessizce yanlış kopyayı import
edebilirdi — makinede iki checkout varsa gerçek bir tuzak).
"""

import os

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PACK = {
    "name": "cabinet",
    "sys_path": [PROJECT_DIR],
}
