\version "2.24.0"
% Berceuse, op. 49 n° 4. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  a8 a | c'4. a8 a4 | c'2 a8 c' | f'4 e'4. d'8 | d'4 c' g8 a | bes4. g8 g a |
  bes2 g8 bes | e' d' c'4 e' | f'2 f8 f | f'2 d'8 bes | c'2 a8 f | bes4 c' d' | c'2 f8 f |
  f'2 d'8 bes | c'2 a8 f | bes4 a g | f2 |
}
gauche = {
  r4 | f4 c' a | f c' a | f c' a | f c' a | c g e | c g e | c g e | f c' a | bes, f bes |
  f c' a | c g e | f c' a | bes, f bes | f c' a | c g e | f2 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key f \major \time 3/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key f \major \time 3/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
