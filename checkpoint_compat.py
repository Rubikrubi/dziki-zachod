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

def can_resume_older_checkpoint(world, checkpoint: dict) -> bool:
    level_id = world.level.get("id")
    old, current = checkpoint.get("layout_version", 0), world.level.get("layout_version", 0)
    side_route = SIDE_ROUTE_LAYOUTS.get(level_id)
    ladders = LADDER_LAYOUTS.get(level_id)
    direct = (old, current) in (side_route, ladders)
    # Obie aktualizacje zachowały pozycje checkpointów i istniejące nagrody.
    chained = (side_route is not None and ladders is not None
               and side_route == (old, ladders[0]) and ladders[1] == current)
    if not (direct or chained):
        return False

    position = (checkpoint["x"], checkpoint["bottom"])
    # Zakup może zapisać gracza przed dotarciem do pierwszego checkpointu.
    known = position == tuple(world.spawn) or any(
        position[0] == cp.x and abs(position[1] - cp.bottom) <= 16 for cp in world.checkpoints
    )
    return known and world.checkpoint_position(*position) == position
