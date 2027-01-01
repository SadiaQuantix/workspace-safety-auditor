from scripts.discover_onvif_cameras import parse_probe_match


def test_parse_probe_match_extracts_service_url_and_endpoint():
    xml = b"""<Envelope xmlns:a="urn:addressing" xmlns:d="urn:discovery">
      <Header/><Body><d:ProbeMatches><d:ProbeMatch>
      <a:EndpointReference><a:Address>urn:uuid:camera-1</a:Address></a:EndpointReference>
      <d:XAddrs>http://192.168.1.20:8080/onvif/device_service</d:XAddrs>
      <d:Scopes>onvif://www.onvif.org/type/Network_Video_Transmitter</d:Scopes>
      </d:ProbeMatch></d:ProbeMatches></Body></Envelope>"""
    result = parse_probe_match(xml)
    assert result is not None
    assert result["endpoint"] == "urn:uuid:camera-1"
    assert result["service_urls"] == ["http://192.168.1.20:8080/onvif/device_service"]


def test_parse_probe_match_rejects_malformed_or_missing_xaddr():
    assert parse_probe_match(b"<not-xml") is None
    assert parse_probe_match(b"<Envelope><Body/></Envelope>") is None
