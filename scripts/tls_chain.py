"""Some government sites leave the intermediate certificate out of their TLS handshake. This builds a normal verifying
context and adds the missing intermediate, fetched from the address the site's own certificate names (AIA)."""
import ssl, urllib.request


def context(host):
    ctx = ssl.create_default_context()
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives.serialization import Encoding
        leaf = x509.load_pem_x509_certificate(ssl.get_server_certificate((host, 443)).encode())
        for _ in range(3):
            aia = leaf.extensions.get_extension_for_class(x509.AuthorityInformationAccess).value
            url = next(d.access_location.value for d in aia if d.access_method._name == "caIssuers")
            raw = urllib.request.urlopen(url, timeout=60).read()
            try:
                leaf = x509.load_der_x509_certificate(raw)
            except Exception:
                leaf = x509.load_pem_x509_certificate(raw)
            ctx.load_verify_locations(cadata=leaf.public_bytes(Encoding.PEM).decode())
    except Exception as e:
        pass
    return ctx
