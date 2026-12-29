CBC_INDICATORS = (
    ("HGB", "Гемоглобин"),
    ("RBC", "Эритроциты"),
    ("PLT", "Тромбоциты"),
    ("HCT", "Гематокрит"),
    ("WBC", "Лейкоциты"),
    ("BAND", "Пал"),
    ("SEG", "Сегм"),
    ("LYM", "Лимф"),
    ("MON", "Мон"),
    ("ESR", "СОЭ"),
)

OPTIONAL_CBC_INDICATORS = (
    ("MYELO", "Миелоциты"),
    ("META", "Метамиелоциты"),
)

COAGULOGRAM_INDICATORS = (
    ("APTT", "АЧТВ"),
    ("PTI", "ПТИ"),
    ("PT", "ПВ"),
    ("INR", "МНО"),
    ("FIB", "Фибриноген"),
    ("DDIMER", "Д-димер"),
)

BIOCHEMISTRY_INDICATORS = (
    ("TP", "Общий белок"),
    ("ALT", "АЛТ"),
    ("AST", "АСТ"),
    ("TBIL", "Общ. билирубин"),
    ("DBIL", "Пр. билирубин"),
    ("K", "Калий"),
    ("NA", "Натрий"),
    ("CREA", "Креатинин"),
    ("UREA", "Мочевина"),
    ("GLU", "Глюкоза"),
)

ADDITIONAL_INDICATORS = (
    ("ALB", "Альбумин"),
    ("CRP", "СРБ"),
    ("PCT", "Прокальцитонин"),
    ("CA", "Кальций"),
    ("TNI", "Тропонин"),
)

DEFAULT_FLUID_INDICATORS = (
    "ВВЕДЕНО",
    "ВЫДЕЛЕНО",
)

MIN_TABLE_ROWS = 10

FLUID_START_ROW = 7
