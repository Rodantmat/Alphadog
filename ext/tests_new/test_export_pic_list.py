import export_pic_list as E


def test_list_lines_skip_refused_sites_and_tabs():
    out = list(E.rows([("7701", "A\tname", None, "https://ok.example/a.jpg", "https://www.krika.co/b.jpg", None)], {"www.krika.co"}))
    assert out == ["7701_01\t7701\thttps://ok.example/a.jpg\tA name\t"]
