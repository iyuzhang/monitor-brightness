.PHONY: test check deb install uninstall

test:
	python3 -m unittest discover -s tests -v

check: test
	python3 -m py_compile app.py brightness_backend.py
	sh -n install.sh monitor-brightness tests/fake-bin/ddcutil packaging/build-deb.sh packaging/debian/postinst

deb:
	./packaging/build-deb.sh

install:
	./install.sh

uninstall:
	./install.sh --uninstall
