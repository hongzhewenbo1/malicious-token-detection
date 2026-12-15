PYTHON ?= python3

.PHONY: test evaluate report

test:
	$(PYTHON) -m unittest discover -s tests -v

evaluate:
	$(PYTHON) -m detector evaluate

report: evaluate
	cd report && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
	cp report/main.pdf final-report.pdf
