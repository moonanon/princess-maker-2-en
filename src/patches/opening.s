; Subtitles of the opening, drawn as sprites while the voice speaks (10-opening.py). STUB stands in the overlay of the opening, in the
; stray copy of its own code from $BEB0 on; MAIN, the letters and the tables are read from the disc into memory the opening leaves free:
;   bank $7A  $8A00 letters, $9A00 the row being drawn   (at $8000 while we run)
;   bank $7C  $D000 MAIN, tables, more letters           (at $C000)
;   bank $7D  $8000 the captions: first those of track 04, then those of the guardian
.setcpu "huc6280"
.import SECTOR, GUARDIAN        ; where the files stand on the disc, counted as the game does
.export begin, guard, loop, hook, date, zero
.export widths, letlo, lethi    ; for the listing

BUF     = $9A00                 ; 3 planes of 16 rows of 32 bytes
SPRITES = $4140                 ; entries 40 to 55 of the game's list: never used in the opening
PAL     = 14
src = $F8                       ; the parameter bytes of the BIOS: free between two calls
dst = $FA
p0  = $FC
p1  = $FD
p2  = $FE
cnt = $FF

.segment "STUB"
; In the place of `jsr $A941` before track 04 begins: everything into memory
begin:  phx
        phy
        tma #$40
        pha
        tma #$10
        pha
        lda #$1A                ; pages of the game's own count: bank $7A, $7C, $7D
        jsr $3000
        tam #$10
        lda #<file1
        ldx #$8A
        jsr read
        lda #$1C
        jsr $3000
        tam #$40
        lda #<file2
        ldx #$D0
        jsr read
        lda #<file3
        jsr cues
        pla
        tam #$10
        pla
        tam #$40
        ply
        plx
        jmp $A941
; the captions of descriptor A, to $8000 of bank $7D; and none is shown
cues:   pha
        lda #$1D
        jsr $3000
        tam #$10
        pla
        ldx #$80
        jsr read
        lda #1
        sta on
        ldx #3
        bra far
read:   sta $F8
        lda #>file1
        sta $F9
        stz $FA
        stx $FB
        jmp $3F8B               ; whole sectors to $FA/$FB
; In the place of `jsr $A9A8` before the track of guardian A
guard:  pha
        clc
        adc #<GUARDIAN
        sta file3
        lda #>GUARDIAN
        adc #0
        sta file3+1
        tma #$10
        pha
        lda #<file3
        jsr cues
        pla
        tam #$10
        pla
        jmp $A9A8
; In the place of `jsr $B861`, which writes the numbers of the date between Japanese signs
date:   ldx #6
; Entry X of MAIN, with its memory in place
far:    stx @go+1
        tma #$40
        pha
        tma #$10
        pha
        lda #$1C
        jsr $3000
        tam #$40
        lda #$1A
        jsr $3000
        tam #$10
@go:    jsr $D000
        pla
        tam #$10
        pla
        tam #$40
        rts
; In the place of `lda $A180` in the routine every wait of the opening calls
hook:   lda on
        beq @out
        phx
        phy
        clx
        lda $A180               ; the player skips it all: take the letters away
        beq :+
        stz on
        ldx #3
:       bsr far
        ply
        plx
@out:   lda $A180
        rts
; Two waits that did not call it: `lda $BB46; beq` on itself
loop:   jsr $A3FA
        lda $BB46
        rts
on:     .byte 0
zero:   .word 0
.assert >file1 = >(file3+3), error, "descriptors cross a page"
file1:  .byte <SECTOR, >SECTOR, ^SECTOR, 2
file2:  .byte <(SECTOR+2), >(SECTOR+2), ^(SECTOR+2), 2
file3:  .byte <(SECTOR+4), >(SECTOR+4), ^(SECTOR+4), 1

.segment "MAIN"
        jmp poll
        jmp reset
        jmp today

reset:  stz next
        lda #$80
        sta next+1
        stz shown
hide:   stz SPRITES
        tii SPRITES, SPRITES+1, 127
        rts

poll:   lda $10                 ; once a frame
        cmp frame
        bne :+
        rts
:       sta frame
        lda shown
        beq :+
        jsr light               ; the scenes fade and flash: the letters stay as they are
:       lda $A171               ; the game's own choice of clock
        bne @soft
        lda #<sub
        sta $FA
        lda #>sub
        sta $FB
        jsr $E01E               ; CD_SUBQ: state, control, track, index, minute, second, frame
        tax
        bne @soft
        lda sub
        cmp #3                  ; the end of the track is told only once: the game, which waits for it at $A497, hears it from us
        bne @time
        sta $A171
        rts
@soft:  tii $A16D, sub+4, 3
@time:  lda #$1D
        jsr $3000
        tam #$10
        lda next
        sta src
        lda next+1
        sta src+1
        cly
@cmp:   lda sub+4,y
        cmp (src),y
        bcc @back
        bne @due
        iny
        cpy #3
        bne @cmp
@due:   ldy #3
        lda (src),y             ; length of the whole entry
        tax
        cly
@copy:  lda (src),y
        sta cur,y
        iny
        dex
        bne @copy
        clc
        tya
        adc next
        sta next
        bcc :+
        inc next+1
:       jsr letters
        jsr hide
        lda cur+4
        sta shown
        beq @rts
        jmp show
@back:  jsr letters
@rts:   rts
letters: lda #$1A
        jsr $3000
        tam #$10
        rts

; cur: minute, second, frame, length, rows, colours, then for each row: x, y, VRAM (high byte), sprites, text, 00
show:   jsr $31DF               ; two frames, until the old letters are off the screen: the new ones take their memory
        jsr $31DF
        jsr draw
        jsr shadow
        jmp light

draw:   lda cur+4
        sta rows
        ldx #6
        stx at
        stz ent
        stz list
        tii list, list+1, 127
@row:   ldx at
        lda cur,x
        sta x0
        lda cur+1,x
        sta y0
        lda cur+2,x
        sta vram
        lda cur+3,x
        sta units
        inx
        inx
        inx
        inx
        stz pen
        stz BUF
        tii BUF, BUF+1, 1535
@char:  lda cur,x
        inx
        cmp #0
        beq @done
        phx
        jsr letter
        plx
        bra @char
@done:  stx at
        jsr upload
        jsr sprites
        dec rows
        bne @row
        tii list, SPRITES, 128  ; all rows at once
        rts

letter: sec
        sbc #$20
        tay
        lda letlo,y
        sta src
        lda lethi,y
        sta src+1
        lda pen
        pha
        and #7
        sta shift
        clc
        lda widths,y
        adc pen
        sta pen
        pla
        lsr a
        lsr a
        lsr a
        sta dst
        lda #>BUF
        sta dst+1
        lda src+1
        beq @blank
        lda #48
        sta cnt
@line:  lda (src)
        sta p0
        ldy #1
        lda (src),y
        sta p1
        ora p0
        beq @next
        stz p2
        ldx shift
        beq @put
@shift: lsr p0
        ror p1
        ror p2
        dex
        bne @shift
@put:   lda (dst)
        ora p0
        sta (dst)
        lda p1
        beq :+
        ora (dst),y
        sta (dst),y
:       lda p2
        beq @next
        iny
        ora (dst),y
        sta (dst),y
@next:  clc
        lda src
        adc #2
        sta src
        bcc :+
        inc src+1
        clc
:       lda dst
        adc #32
        sta dst
        bcc :+
        inc dst+1
:       dec cnt
        bne @line
@blank: rts

; The row into video memory: cells of 16 x 16, four planes of 16 words each
upload: inc $27                 ; no sprite list is sent meanwhile
        cla
        ldx vram
        jsr $E0AE               ; write address
        lda units
        asl a
        sta cnt
        stz col
@cell:  lda #>BUF
        sta dst+1
        ldx #3
@plane: lda col
        sta dst
        lda #16
        sta p0
@word:  ldy #1
        lda (dst),y
        sta a:$0002
        lda (dst)
        sta a:$0003
        clc
        lda dst
        adc #32
        sta dst
        bcc :+
        inc dst+1
:       dec p0
        bne @word
        dex
        bne @plane
        ldx #16                 ; the fourth plane is empty
@none:  stz a:$0002
        stz a:$0003
        dex
        bne @none
        inc col
        inc col
        dec cnt
        bne @cell
        dec $27
        rts

; 32 x 16 each, side by side
sprites: ldy ent
        lda vram                ; pattern = address / 32
        stz p1
        asl a
        rol p1
        asl a
        rol p1
        asl a
        rol p1
        sta p0
        clc
        lda x0
        adc #32
        sta src
        cla
        adc #0
        sta src+1
        ldx units
@one:   clc
        lda y0
        adc #64
        sta list,y
        cla
        adc #0
        sta list+1,y
        lda src
        sta list+2,y
        lda src+1
        sta list+3,y
        lda p0
        sta list+4,y
        lda p1
        sta list+5,y
        lda #$80|PAL
        sta list+6,y
        lda #1
        sta list+7,y
        clc
        lda src
        adc #32
        sta src
        bcc :+
        inc src+1
        clc
:       lda p0
        adc #4
        sta p0
        bcc :+
        inc p1
:       tya
        clc
        adc #8
        tay
        dex
        bne @one
        sty ent
        rts

; The four colours in use: into the game's own copy, and at once into the hardware
shadow: jsr colours
        cly
@c:     lda pals,x
        sta $2A00+PAL*32+8,y
        inx
        iny
        cpy #8
        bne @c
        rts
light:  jsr colours
        php
        sei
        lda #PAL*16+4
        sta $0402
        lda #1
        sta $0403
        ldy #4
@c:     lda pals,x
        sta $0404
        lda pals+1,x
        sta $0405
        inx
        inx
        dey
        bne @c
        plp
        rts
colours: lda cur+5
        asl a
        asl a
        asl a
        tax
        rts

; "January 1, 1210" in the middle of the black screen; it fades with the picture (palette 0), and `guard` takes it away
today:  jsr hide
        lda $422F
        dec a
        asl a
        tay
        lda months,y
        sta src
        lda months+1,y
        sta src+1
        cly
        ldx #10
@name:  lda (src),y
        beq @day
        sta cur,x
        iny
        inx
        bra @name
@day:   lda #' '
        sta cur,x
        inx
        lda $4230
        sta $F8
        stz $F9
        lda #2
        jsr number
        lda #','
        sta cur,x
        inx
        lda #' '
        sta cur,x
        inx
        lda $422D
        sta $F8
        lda $422E
        sta $F9
        lda #4
        jsr number
        stz cur,x
        lda #1
        sta cur+4
        sta cur+5
        lda #104
        sta cur+7
        lda #$70
        sta cur+8
        lda #6
        sta cur+9
        stz pen                 ; its width, to centre it
        ldx #10
@w:     lda cur,x
        beq @mid
        sec
        sbc #$20
        tay
        clc
        lda widths,y
        adc pen
        sta pen
        inx
        bra @w
@mid:   lsr pen
        sec
        lda #160
        sbc pen
        sta cur+6
        jsr draw
        jsr shadow
        stz $3E36+PAL           ; the fades that follow take this palette along
        rts
; $F8/$F9 in A digits at most, through the routine of the original, to cur,x
number: phx
        sta $BB4B
        pha
        jsr $B929               ; -> ($0E), with blanks in front
        ply
        sty cnt
        plx
        cly
@d:     lda ($0E),y
        cmp #' '
        beq :+
        sta cur,x
        inx
:       iny
        cpy cnt
        bne @d
        rts

frame:  .byte 0
shown:  .byte 0
next:   .word $8000
sub:    .res 10
rows:   .byte 0
at:     .byte 0
ent:    .byte 0
x0:     .byte 0
y0:     .byte 0
vram:   .byte 0
units:  .byte 0
pen:    .byte 0
shift:  .byte 0
col:    .byte 0
cur:    .res 128
list:   .res 128
.include "tables.inc"
