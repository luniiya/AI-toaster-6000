PY ?= python3

.PHONY: all test analysis renders preview report clean

all: test analysis renders report

test:
	$(PY) -m pytest -q tests

analysis:
	$(PY) analysis/face_sheet.py
	$(PY) analysis/engineering.py > /dev/null

renders:            # ~20 min on 2 CPU cores
	$(PY) blender/render.py --out report/renders --tex report/renders

preview:            # 35 % res, 8 spp, ~1 min
	$(PY) blender/render.py --out /tmp/preview --tex report/renders --preview

report:
	$(PY) -c "import typst; typst.compile('report/report.typ', output='report/AI-toaster-6000-report.pdf', root='.')"

clean:
	rm -rf /tmp/preview report/AI-toaster-6000-report.pdf
