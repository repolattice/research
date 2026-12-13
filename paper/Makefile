.PHONY: all clean

all: repolattice-paper.pdf

repolattice-paper.pdf: main.tex references.bib ../figures/paper_fig1_spectrum_and_efficiency.png ../figures/paper_fig2_scaling_cliff.png ../figures/paper_fig3_lifecycle_economics.png
	pdflatex -interaction=nonstopmode main.tex
	bibtex main
	pdflatex -interaction=nonstopmode main.tex
	pdflatex -interaction=nonstopmode main.tex
	cp main.pdf repolattice-paper.pdf

clean:
	rm -f main.aux main.bbl main.blg main.log main.out main.pdf main.toc
