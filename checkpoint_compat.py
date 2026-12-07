"""Jawne, jednokierunkowe przejścia między sprawdzonymi wersjami plansz.

Sam identyfikator planszy ani obecność dawnego markera nie wystarcza: po
następnej edycji układu obowiązuje normalny powrót na początek. Każda para
poniżej zostaje dopisana po potwierdzeniu pozycji startu i checkpointów.
"""

# Klucze są identyfikatorami, nie pozycją w menu. Wartości: (dawny, obecny).
SIDE_ROUTE_LAYOUTS: dict[str, tuple[int, int]] = {
    "33_mglisty_las": (1331958902, 1357052526),
    "34_echa_pod_modra_skala": (440585424, 649603694),
    "35_ruchome_wydmy": (492505089, 492271010),
    "36_sniezny_gosciniec": (1272293221, 1407490284),
    "37_ostatni_tramwaj": (133231477, 1318486420),
    "38_zar_pod_siodlem": (1176339622, 537140906),
    "39_topiel_zegarmistrza": (1787569007, 1298866669),
    "40_mosty_ponad_chmurami": (454917987, 675240248),
    "41_bramy_zapomnianego_fortu": (877012745, 804411808),
    "42_serce_fabryki": (1091763104, 436177265),
    "43_trzesawisko_martwych_wierzb": (2018161650, 481022946),
    "44_blekitna_szczelina": (1368979112, 969188895),
    "45_twierdza_czarnego_kurka": (320698902, 1777212639),
    "46_gwiezdna_poczta": (94953365, 1481988755),
    "47_korony_sekwoi": (358718305, 827155023),
    "48_grota_zelaznych_dzwonow": (2068779255, 1603374515),
    "49_czerwone_slonce_nad_saltillo": (1315024519, 116156540),
    "50_zawieja_nad_polnocnym_torem": (1159891737, 190524779),
    "51_godzina_wilka": (1200798614, 682125052),
    "52_kuznia_pod_wulkanem": (462432024, 1245991620),
    "53_zatopiona_straznica": (1035647387, 1198100471),
    "54_na_krawedzi_burzy": (2025011778, 2138056464),
    "55_labirynt_zlamanych_filarow": (772468897, 1920620757),
    "56_prasa_o_polnocy": (1015125328, 1554372826),
    "57_bagno_blednych_ogni": (709008284, 20076452),
    "58_lodowe_gardlo": (448147433, 1165203483),
    "59_zamek_bez_bramy": (1209700249, 410950801),
    "60_ostatni_swit_nad_preria": (1414017075, 2104693691),
}


def can_resume_older_checkpoint(world, checkpoint: dict) -> bool:
    expected = SIDE_ROUTE_LAYOUTS.get(world.level.get("id"))
    if expected != (checkpoint.get("layout_version", 0), world.level.get("layout_version", 0)):
        return False

    position = (checkpoint["x"], checkpoint["bottom"])
    # Zakup może zapisać gracza przed dotarciem do pierwszego checkpointu.
    known = position == tuple(world.spawn) or any(
        position[0] == cp.x and abs(position[1] - cp.bottom) <= 16 for cp in world.checkpoints
    )
    return known and world.checkpoint_position(*position) == position
