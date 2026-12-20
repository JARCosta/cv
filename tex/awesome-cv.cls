%% Start of file `awesome-cv.cls'.
% Awesome CV Class File
%
% This document has been edited by the MIT Biological Engineering Communication Lab
% Author: Divya Ramamoorthy
%
% The original version of the resume template has been downloaded from:
% https://github.com/posquit0/Awesome-CV
% Author:
% Claud D. Park <posquit0.bj@gmail.com>
% http://www.posquit0.com
%
% Notes:
% 1) This class file defines the structure and layout of the template file (cv.tex, resume.tex).
% 2) It has been written in such a way that under most circumstances you
% should not need to edit it.
%
% Class license:
% LPPL v1.3c (http://www.latex-project.org/lppl)
%



%-------------------------------------------------------------------------------
%                Identification
%-------------------------------------------------------------------------------
% region identification
\ProvidesClass{awesome-cv}[2017/02/05 v1.6.1 Awesome Curriculum Vitae Class]
\NeedsTeXFormat{LaTeX2e}


%-------------------------------------------------------------------------------
%                Class options
%
% (need to be done before the external package loading, for example because
% we need \paperwidth, \paperheight and \@ptsize to be defined before loading
% geometry and fancyhdr)
%-------------------------------------------------------------------------------
% Options for draft or final
\DeclareOption{draft}{\setlength\overfullrule{5pt}}
\DeclareOption{final}{\setlength\overfullrule{0pt}}
% Inherit options of article
\DeclareOption*{%
  \PassOptionsToClass{\CurrentOption}{article}
}
\ProcessOptions\relax
\LoadClass{article}
% endregion identification


%-------------------------------------------------------------------------------
%                3rd party packages
%-------------------------------------------------------------------------------
% region packages
% Needed to make fixed length table
\RequirePackage{array}
% Needed to handle list environment
\RequirePackage{enumitem}
% Needed to handle text alignment
\RequirePackage{ragged2e}
% Needed to configure page layout
\RequirePackage{geometry}
% Needed to make header & footer effeciently
\RequirePackage{fancyhdr}
% Needed to manage colors
\RequirePackage{xcolor}
% Needed to use \if-\then-\else statement
\RequirePackage{xifthen}
% Needed to use a toolbox of programming tools
\RequirePackage{etoolbox}
% Needed to manage fonts
\RequirePackage[quiet]{fontspec}
% To support LaTeX quoting style
\defaultfontfeatures{Ligatures=TeX}
% Needed to use icons from font-awesome
% (https://github.com/posquit0/latex-fontawesome)
\defaultfontfeatures[FontAwesome]{Path=fonts/}
\RequirePackage{fontawesome}
\RequirePackage[default,opentype]{sourcesanspro}
% Needed to deal a paragraphs
\RequirePackage{parskip}
% Needed to deal hyperlink
\RequirePackage[hidelinks,unicode]{hyperref}
\hypersetup{%
  pdftitle={},
  pdfauthor={},
  pdfsubject={},
  pdfkeywords={}
}

% Reduce discretionary hyphenation and give TeX a little more room before it
% resorts to poor breaks in dense CV text.
\hyphenpenalty=10000
\exhyphenpenalty=10000
\emergencystretch=2em
% endregion packages


%-------------------------------------------------------------------------------
%                Configuration for directory locations
% region directory locations
%-------------------------------------------------------------------------------
% Configure a directory location for fonts(default: 'fonts/')
\newcommand*{\fontdir}[1][fonts/]{\def\@fontdir{#1}}
\fontdir


% endregion directory locations
%-------------------------------------------------------------------------------
%                Configuration for layout
% region page layout
%-------------------------------------------------------------------------------
%% Page Layout
% Configure page margins with geometry
\geometry{left=2.0cm, top=1.5cm, right=2.0cm, bottom=2.0cm, footskip=.5cm}

%% Header & Footer
% Set offset to each header and footer
\fancyhfoffset{0em}
% Remove head rule
\renewcommand{\headrulewidth}{0pt}
% Clear all header & footer fields
\fancyhf{}
% Enable if you want to make header or footer using fancyhdr
\pagestyle{fancy}


% endregion page layout
%-------------------------------------------------------------------------------
%                Configuration for colors
% region colors
%-------------------------------------------------------------------------------
% Gray-scale colors
\definecolor{darkgray}{HTML}{333333}
\definecolor{gray}{HTML}{5D5D5D}
\definecolor{lightgray}{HTML}{999999}
% Text colors
\definecolor{darktext}{HTML}{414141}
\colorlet{text}{darkgray}
\colorlet{graytext}{gray}
\colorlet{lighttext}{lightgray}
\definecolor{awesome-red}{HTML}{DC3522}
\colorlet{awesome}{awesome-red}

% Boolean value to switch section color highlighting
\newbool{acvSectionColorHighlight}
\setbool{acvSectionColorHighlight}{true}

% Awesome section color
\def\@sectioncolor#1#2#3{%
  \ifbool{acvSectionColorHighlight}{{\color{awesome}#1#2#3}}{#1#2#3}%
}


% endregion colors
%-------------------------------------------------------------------------------
%                Configuration for fonts
% region fonts
%-------------------------------------------------------------------------------
% Set font for header (default is Roboto)
\newfontfamily\headerfont[
  Path=\@fontdir,
  UprightFont=*-Regular,
  ItalicFont=*-Italic,
  BoldFont=*-Bold,
  BoldItalicFont=*-BoldItalic,
]{Roboto}

\newfontfamily\headerfontlight[
  Path=\@fontdir,
  UprightFont=*-Thin,
  ItalicFont=*-ThinItalic,
  BoldFont=*-Medium,
  BoldItalicFont=*-MediumItalic,
]{Roboto}

\newcommand*{\footerfont}{\sourcesanspro}
\newcommand*{\bodyfont}{\sourcesanspro}
\newcommand*{\bodyfontlight}{\sourcesansprolight}

% endregion fonts
%-------------------------------------------------------------------------------
%                Configuration for styles
% region styles
%-------------------------------------------------------------------------------
% Configure styles for each CV elements
% For fundamental structures
\newcommand*{\headerfirstnamestyle}[1]{{\fontsize{32pt}{1em}\headerfontlight\color{graytext} #1}}
\newcommand*{\headerlastnamestyle}[1]{{\fontsize{32pt}{1em}\headerfont\bfseries\color{text} #1}}
\newcommand*{\headerpositionstyle}[1]{{\fontsize{7.6pt}{1em}\bodyfont\scshape\color{awesome} #1}}
\newcommand*{\headeraddressstyle}[1]{{\fontsize{8pt}{1em}\headerfont\itshape\color{lighttext} #1}}
\newcommand*{\headersocialstyle}[1]{{\fontsize{6.8pt}{1em}\headerfont\color{text} #1}}
\newcommand*{\footerstyle}[1]{{\fontsize{8pt}{1em}\footerfont\scshape\color{lighttext} #1}}
\newcommand*{\sectionstyle}[1]{{\fontsize{16pt}{1em}\bodyfont\bfseries\color{text}\@sectioncolor #1}}
\newcommand*{\paragraphstyle}{\fontsize{9pt}{1em}\bodyfontlight\upshape\color{text}}

% For elements of entry
\newcommand*{\entrytitlestyle}[1]{{\fontsize{10pt}{1em}\bodyfont\bfseries\color{darktext} #1}}
\newcommand*{\entrypositionstyle}[1]{{\fontsize{8pt}{1em}\bodyfont\color{graytext} #1}}
\newcommand*{\entrydatestyle}[1]{{\fontsize{8pt}{1em}\bodyfontlight\slshape\color{graytext} #1}}
\newcommand*{\entrylocationstyle}[1]{{\fontsize{9pt}{1em}\bodyfontlight\slshape\color{awesome} #1}}
\long\def\descriptionstyle#1{{\fontsize{9pt}{1em}\bodyfontlight\upshape\color{text} #1}}

% For elements of skill
\newcommand*{\skilltypestyle}[1]{{\fontsize{10pt}{1em}\bodyfont\bfseries\color{darktext} #1}}
\newcommand*{\skillsetstyle}[1]{{\fontsize{9pt}{1em}\bodyfontlight\color{text} #1}}

% endregion styles
%-------------------------------------------------------------------------------
%                Commands for personal information
% region personal information
%-------------------------------------------------------------------------------
\newcommand*{\name}[2]{\def\@firstname{#1}\def\@lastname{#2}}
\newcommand*{\address}[1]{\def\@address{#1}}
\newcommand*{\position}[1]{\def\@position{#1}}
\newcommand*{\mobile}[1]{\def\@mobile{#1}}
\newcommand*{\email}[1]{\def\@email{#1}}
\newcommand*{\github}[1]{\def\@github{#1}}
\newcommand*{\linkedin}[1]{\def\@linkedin{#1}}

% endregion personal information
%-------------------------------------------------------------------------------
%                Commands for extra
% region layout settings
%-------------------------------------------------------------------------------
%% Define helper macros a user can change easily
% Header
\newcommand{\acvHeaderNameDelim}{\space}
\newcommand{\acvHeaderAfterNameSkip}{.4mm}
\newcommand{\acvHeaderAfterPositionSkip}{.4mm}
\newcommand{\acvHeaderAfterAddressSkip}{-.5mm}
\newcommand{\acvHeaderIconSep}{\space}
\newcommand{\acvHeaderSocialSep}{\quad\textbar\quad}
\newcommand{\acvHeaderAfterSocialSkip}{6mm}

\newcommand{\acvSectionTopSkip}{3mm}
\newcommand{\acvEntryTopSkip}{-5.5mm}


% endregion layout settings
%-------------------------------------------------------------------------------
%                Commands for utilities
% region utilities
%-------------------------------------------------------------------------------
% Use to align an element of tabular table
\newcolumntype{L}[1]{>{\raggedright\let\newline\\\arraybackslash\hspace{0pt}}m{#1}}
\newcolumntype{R}[1]{>{\raggedleft\let\newline\\\arraybackslash\hspace{0pt}}m{#1}}

% Use to draw horizontal line with specific thickness
\def\vhrulefill#1{\leavevmode\leaders\hrule\@height#1\hfill \kern\z@}

% Use to execute conditional statements by checking empty string
\newcommand*{\ifempty}[3]{\ifthenelse{\isempty{#1}}{#2}{#3}}


% endregion utilities
%-------------------------------------------------------------------------------
%                Commands for elements of CV structure
%-------------------------------------------------------------------------------
% region header
% Define a header for CV
% Usage: \makecvheader
\newcommand*{\makecvheader}{%
  \begingroup


  \noindent
  \begin{minipage}[c]{0.68\textwidth}
    \raggedright
    \headerfirstnamestyle{\@firstname}\headerlastnamestyle{{}\acvHeaderNameDelim\@lastname}%
  \end{minipage}%
  \begin{minipage}[c]{0.32\textwidth}
    \raggedleft
    \headerpositionstyle{\@position\\[\acvHeaderAfterPositionSkip]}%
    \headeraddressstyle{\@address}%
  \end{minipage}%

  \par\vspace{\acvHeaderAfterNameSkip}%
  % \centering
  \headersocialstyle{%
    \faMobile\acvHeaderIconSep\@mobile
    \acvHeaderSocialSep
    \href{mailto:\@email}{\faEnvelope\acvHeaderIconSep\@email}
    \acvHeaderSocialSep
    \href{https://github.com/\@github}{\faGithubSquare\acvHeaderIconSep\@github}
    \acvHeaderSocialSep
    \href{https://www.linkedin.com/in/\@linkedin}{\faLinkedinSquare\acvHeaderIconSep\@linkedin}
  } %\\[\acvHeaderAfterSocialSkip]%
  \endgroup
}
% endregion header

% region footer
% Usage: \makecvfooter{<left>}{<center>}{<right>}
\newcommand*{\makecvfooter}[3]{%
  \fancyfoot{}
  \fancyfoot[L]{\footerstyle{#1}}
  \fancyfoot[C]{\footerstyle{#2}}
  \fancyfoot[R]{\footerstyle{#3}}
}
% endregion footer

% region section headings
\newcommand{\cvsection}[1]{%
  \par\addvspace{\acvSectionTopSkip}%
  \noindent\sectionstyle{#1}%
  \phantomsection
  \color{gray}\vhrulefill{0.9pt}\par
}
% endregion section headings

% region section content
% Define a paragraph for CV
\newenvironment{cvparagraph}{%
  \paragraphstyle
}{%
  \par
}

% Define an environment for cventries
\newenvironment{cventries}{}{}
% Define an entry of cv information
% Usage: \cventry{<position>}{<title>}{<location>}{<date>}{<description>}{<hidden-description>}
\long\def\cventry#1#2#3#4#5#6{%
  \ifempty{#1#3}{}{\entrypositionstyle{#1} \hfill \entrylocationstyle{#3} \\} %
  \ifempty{#2#4}{}{\entrytitlestyle{#2} \hfill \entrydatestyle{#4} \\[\acvEntryTopSkip]} %
  \descriptionstyle{#5} %
}

\newcommand*{\cvref}[2]{\href{#1}{\uline{#2}}}

% Define an environment for cvskill
\newenvironment{cvskills}{%
  \begin{tabular}{@{} R{4.5cm} @{\hspace{1em}} L{\dimexpr\textwidth-5.5cm-1em\relax} @{}}
}{%
  \end{tabular}\par
}
% Define a line of cv information(skill)
% Usage: \cvskill{<type>}{<skillset>}
\newcommand*{\cvskill}[2]{%
	\skilltypestyle{#1} & \skillsetstyle{#2} \\
}

%-------------------------------------------------------------------------------
% Define an environment for cvitems(for cventry)
\newenvironment{cvitems}{%
  \begin{justify}
  \begin{itemize}[leftmargin=2ex, nosep, noitemsep]
    \setlength{\parskip}{0pt}
    \renewcommand{\labelitemi}{\textbullet}
}{%
  \end{itemize}
  \end{justify}
}
% endregion section content
