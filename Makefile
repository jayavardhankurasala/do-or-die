PYTHON ?= python

.PHONY: lint test dry-publish portal

lint:
	$(PYTHON) -m compileall -q Workspace tests
	$(PYTHON) -m pyflakes Workspace tests
	ruff check Workspace tests --select E,F,W,I --ignore E501

test:
	pytest tests -v

dry-publish:
	$(PYTHON) Workspace/publish_social.py --publish mariana_bedroom --langs en,hi,te --platforms youtube,instagram --dry-run

portal:
	$(PYTHON) Workspace/phone_portal.py
