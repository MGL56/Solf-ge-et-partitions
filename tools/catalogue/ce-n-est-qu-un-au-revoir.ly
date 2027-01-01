\version "2.24.0"
% Ce n'est qu'un au revoir. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  c4 | f4. f8 f4 a | g4. f8 g4 a | f4. f8 a4 c' | d'2. d'4 | c'4. a8 a4 f | g4. f8 g4 a |
  f4. d8 d4 c | f2. d'4 | c'4. a8 a4 f | g4. f8 g4 d' | c'4. a8 a4 c' | d'2. d'4 |
  c'4. a8 a4 f | g4. f8 g4 a | f4. d8 d4 c | f2. |
}
gauche = {
  r4 | f1 | c | f | bes, | f | c | bes,2. c4 | f1 | f | c | f | bes, | f | c | bes,2. c4 |
  f2. |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key f \major \time 4/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key f \major \time 4/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
