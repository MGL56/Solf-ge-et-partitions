\version "2.24.0"
% Symphonie du Nouveau Monde : thème du Largo. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  e4. g8 g2 | e4. d8 c2 | d4 e g4. e8 | d1 | e4. g8 g2 | e4. d8 c2 | d4 e d4. c8 | c1 |
  a4. c'8 c'2 | b4 g a2 | a4 c' b g | a1 | a4. c'8 c'2 | b4 g a2 | a4 c' b g | a1 |
  e4. g8 g2 | e4. d8 c2 | d4 e g4. e8 | d1 | e4. g8 g2 | e4. d8 c2 | d4 e d4. c8 | c1 |
}
gauche = {
  c1 | c | g | g | c | c | g | c | f | e2 f | f e | f1 | f | e2 f | f e | f1 | c | c | g |
  g | c | c | g | c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
