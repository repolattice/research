.PHONY: all clean

all: repolattice-paper.pdf

repolattice-paper.pdf: main.tex references.bib ../figures/fig1_constraint_spectrum.png ../figures/fig2_trajectory_efficiency.png ../figures/fig3_fullscale_truncation_cliff.png ../figures/fig4_bootstrap_and_writesync.png
	pdflatex -interaction=nonstopmode main.tex
	bibtex main
	pdflatex -interaction=nonstopmode main.tex
	pdflatex -interaction=nonstopmode main.tex
	cp main.pdf repolattice-paper.pdf

clean:
	rm -f main.aux main.bbl main.blg main.log main.out main.pdf main.toc
