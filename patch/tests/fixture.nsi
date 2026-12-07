; Tiny, reproducible NSIS fixture. Only compile it; never run the resulting EXE.
!ifndef OUTPUT
  !error "Pass -DOUTPUT=/absolute/path/to/fixture.exe to makensis"
!endif
Name "7-Zip NSIS overlay regression"
OutFile "${OUTPUT}"
RequestExecutionLevel user
SilentInstall silent
InstallDir "$TEMP\7zip-nsis-overlay-test"
!ifdef SOLID
  SetCompressor /SOLID lzma
!else
  SetCompressor zlib
!endif
Section "Payload"
  SetOutPath "$INSTDIR"
  ; makensis changes its working directory to this script's directory.
  File "payload.txt"
SectionEnd
