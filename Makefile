.PHONY: audit50 check50
audit50:
	python3 -m forensic.build
	python3 -m forensic.smoke
	$(MAKE) check50

check50:
	python3 -m forensic.audit
	python3 -m unittest discover -s tests -p 'test_forensic.py'
