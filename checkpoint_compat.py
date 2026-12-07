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


LADDER_LAYOUTS: dict[str, tuple[int, int]] = {
    "33_mglisty_las": (1357052526, 1340756460),
    "34_echa_pod_modra_skala": (649603694, 1771283905),
    "35_ruchome_wydmy": (492271010, 1286787386),
    "36_sniezny_gosciniec": (1407490284, 467643946),
    "37_ostatni_tramwaj": (1318486420, 1119896095),
    "38_zar_pod_siodlem": (537140906, 1976307325),
    "39_topiel_zegarmistrza": (1298866669, 790173732),
    "40_mosty_ponad_chmurami": (675240248, 1785543276),
    "41_bramy_zapomnianego_fortu": (804411808, 337605531),
    "42_serce_fabryki": (436177265, 48133836),
    "43_trzesawisko_martwych_wierzb": (481022946, 625410437),
    "44_blekitna_szczelina": (969188895, 120517916),
    "45_twierdza_czarnego_kurka": (1777212639, 2071728977),
    "46_gwiezdna_poczta": (1481988755, 1007819460),
    "47_korony_sekwoi": (827155023, 929929941),
    "48_grota_zelaznych_dzwonow": (1603374515, 946103723),
    "49_czerwone_slonce_nad_saltillo": (116156540, 2019175677),
    "50_zawieja_nad_polnocnym_torem": (190524779, 65439667),
    "51_godzina_wilka": (682125052, 908366780),
    "52_kuznia_pod_wulkanem": (1245991620, 52552337),
    "53_zatopiona_straznica": (1198100471, 2105647176),
    "54_na_krawedzi_burzy": (2138056464, 956166683),
    "55_labirynt_zlamanych_filarow": (1920620757, 1023534920),
    "56_prasa_o_polnocy": (1554372826, 2145337169),
    "57_bagno_blednych_ogni": (20076452, 206149109),
    "58_lodowe_gardlo": (1165203483, 1767896903),
    "59_zamek_bez_bramy": (410950801, 381875173),
    "60_ostatni_swit_nad_preria": (2104693691, 1920114199),
}

# Nowe trasy mogą zachować starszy stan wyłącznie tam, gdzie stare punkty
# i obiekty zachowały położenie, a test potwierdza bezpieczne odrodzenie.
STYLE_LAYOUTS: dict[str, tuple[int, int]] = {
    "33_mglisty_las": (1340756460, 275914272),
    "34_echa_pod_modra_skala": (1771283905, 1104876303),
    "35_ruchome_wydmy": (1286787386, 1508303011),
    "36_sniezny_gosciniec": (467643946, 214750153),
    "37_ostatni_tramwaj": (1119896095, 1081998655),
    "38_zar_pod_siodlem": (1976307325, 1678065865),
    "39_topiel_zegarmistrza": (790173732, 1447239486),
    "40_mosty_ponad_chmurami": (1785543276, 76677374),
    "41_bramy_zapomnianego_fortu": (337605531, 2054032885),
    "42_serce_fabryki": (48133836, 1494804693),
    "43_trzesawisko_martwych_wierzb": (625410437, 1314801506),
    "44_blekitna_szczelina": (120517916, 2142738999),
    "45_twierdza_czarnego_kurka": (2071728977, 788647332),
    "46_gwiezdna_poczta": (1007819460, 970433519),
    "47_korony_sekwoi": (929929941, 528859471),
    "48_grota_zelaznych_dzwonow": (946103723, 1664861342),
    "49_czerwone_slonce_nad_saltillo": (2019175677, 917771443),
    "50_zawieja_nad_polnocnym_torem": (65439667, 2027088281),
    "51_godzina_wilka": (908366780, 96021601),
    "52_kuznia_pod_wulkanem": (52552337, 1355667438),
    "53_zatopiona_straznica": (2105647176, 1084479115),
    "54_na_krawedzi_burzy": (956166683, 981725487),
    "55_labirynt_zlamanych_filarow": (1023534920, 1502253382),
    "56_prasa_o_polnocy": (2145337169, 10489485),
    "57_bagno_blednych_ogni": (206149109, 2060765443),
    "58_lodowe_gardlo": (1767896903, 250374272),
    "59_zamek_bez_bramy": (381875173, 1714584251),
    "60_ostatni_swit_nad_preria": (1920114199, 424659185),
}


def _has_migration_path(level_id, old, current):
    # Przejścia są jednokierunkowe. Dopuszczamy kilka kolejnych zgodnych
    # wydań, ale nie następny, nieznany układ z edytora ani cofnięcie wersji.
    editions = (SIDE_ROUTE_LAYOUTS, LADDER_LAYOUTS, STYLE_LAYOUTS)
    candidate = old
    for edition in editions:
        pair = edition.get(level_id)
        if pair is not None and candidate == pair[0]:
            candidate = pair[1]
            if candidate == current:
                return True
    return False


def can_resume_older_checkpoint(world, checkpoint: dict) -> bool:
    level_id = world.level.get("id")
    old, current = checkpoint.get("layout_version", 0), world.level.get("layout_version", 0)
    if not _has_migration_path(level_id, old, current):
        return False

    position = (checkpoint["x"], checkpoint["bottom"])
    # Zakup może zapisać gracza przed dotarciem do pierwszego checkpointu.
    known = position == tuple(world.spawn) or any(
        position[0] == cp.x and abs(position[1] - cp.bottom) <= 16 for cp in world.checkpoints
    )
    return known and world.checkpoint_position(*position) == position
