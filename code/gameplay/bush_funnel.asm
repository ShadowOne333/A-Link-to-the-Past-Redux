;*****************************************************************
;	Bush funnel
;
; During a Pegasus Boots dash, Link slides around the edge of a bush
; or pot instead of bouncing off it. Walking is unchanged.
;
; Link probes three points ahead of him when he moves: both edges
; and the centre of his body. Vanilla only slides him around a
; corner when he overlaps the obstacle by less than 8 pixels;
; at 8 pixels or more he stops, or bonks if dashing.
;
; With this patch, whenever Link is dashing, only bushes or pots
; block him and his
; path is not blocked on both sides, he slides toward the free side
; (the closest way around). If only his centre is blocked, he takes
; the side nearest to him, and Link's right when he is exactly
; centred on the obstacle. Everything else (signs, rocks, walls,
; blocks, graves) behaves as in vanilla.
;*****************************************************************

; Vertical movement: don't bonk on a centre hit that we will funnel
%fseek($07BDD1)		; 0x03BDD1, originally LDA $0E : AND #$02
	jsl BushFunnel_NoBonkCheckV

; Vertical movement: side-collision handling
%fseek($07BE0F)		; 0x03BE0F, 92 bytes up to $07BE6B
	jsl BushFunnel_DecideV
	cmp #$01 : beq +
	bcs ++
	bra BushFunnel_VDone
+
	jsr $C1A1		; Smash what Link dashed into
	jsr $91F1		; Bonk if dashing
	bra BushFunnel_VDone
++
	jsr $C229		; Move Link's X by $00
	jmp $D485
assert pc() <= $07BE6B|!rombank
%fseek($07BE6B)
BushFunnel_VDone:

; Horizontal movement: don't bonk on a centre hit that we will funnel
%fseek($07C813)		; 0x03C813, originally LDA $0E : AND #$02
	jsl BushFunnel_NoBonkCheckH

; Horizontal movement: side-collision handling
%fseek($07C849)		; 0x03C849, 92 bytes up to $07C8A5
	jsl BushFunnel_DecideH
	cmp #$01 : beq +
	bcs ++
	bra BushFunnel_HDone
+
	jsr $C1A1		; Smash what Link dashed into
	jsr $91F1		; Bonk if dashing
	bra BushFunnel_HDone
++
	jsr $CBC9		; Move Link's Y by $00
	jmp $D485
assert pc() <= $07C8A5|!rombank
%fseek($07C8A5)
BushFunnel_HDone:

%fseek($3E8000)		; 0x1F0000, free space in the expanded ROM
; Y on entry to BushFunnel_Allowed tells it where the probe points are:
; 0 = vertical move, 1 = horizontal move before the X snap-back,
; 2 = horizontal move after it.

BushFunnel_NoBonkCheckV:
	ldy #$00 : bra BushFunnel_NoBonkCheck
BushFunnel_NoBonkCheckH:
	ldy #$01
BushFunnel_NoBonkCheck:
; Returns Z set when Link must not bonk on a centre hit.
	jsr BushFunnel_Allowed : bcs +
	lda $0E : and #$02
	rtl
+
	lda #$00
	rtl

BushFunnel_DecideV:
	ldy #$00
	lda $22 : and #$07 : sta $01	; Sub-tile X position
	lda $2F : cmp #$02 : beq +	; Facing down: Link's right is -X
	lda #$01 : bra BushFunnel_Decide
+
	lda #$FF : bra BushFunnel_Decide

BushFunnel_DecideH:
	ldy #$02
	lda $20 : and #$07 : sta $01	; Sub-tile Y position
	lda $2F : cmp #$04 : beq +	; Facing left: Link's right is -Y
	lda #$01 : bra BushFunnel_Decide
+
	lda #$FF

BushFunnel_Decide:
; In:  A = direction of Link's right along the slide axis, $01 = position & 7
; Out: A = 0 nothing, 1 bonk/stop, 2 slide by $00 (16-bit, sign-extended)
	phx
	pha
	jsr BushFunnel_Allowed : bcc .vanilla
	lda $0E : and #$07 : tax
	lda.l .direction,x : bne .slide
	; Only the centre is blocked: take the nearest side
	lda $01 : cmp #$04 : beq .linksright
	bcc .negative
	lda #$01 : bra .slide
.negative
	lda #$FF : bra .slide
.linksright
	lda 1,s
.slide
	sta $00
	pla
	bra .nudge

.vanilla
	; Same decisions as the original code
	pla
	lda $0E : and #$05 : cmp #$05 : beq .bonk
	lda $0E : and #$04 : beq +
	lda #$FF : bra ++
+
	lda #$01
++
	sta $00
	lda $0E : and #$02 : bne .none
	lda $01 : beq .bonk		; Aligned to the 8-pixel grid
.nudge
	stz $01 : plx
	lda #$02
	rtl
.none
	stz $01 : plx
	lda #$00
	rtl
.bonk
	stz $01 : plx
	lda #$01
	rtl

.direction
	; Probe bits: 1 = low edge, 2 = centre, 4 = high edge
	db $00,$01,$00,$01,$FF,$00,$FF,$00

BushFunnel_Allowed:
; Carry set when Link should slide: not moving diagonally, blocked on
; one side and/or the centre only, only by bushes or pots, and only
; while dashing ($0372).
; The tile handler for bushes (types $50/$51) sets bits 4-6 of $02EF
; for the probes that hit one ($07DE92); the probe start clears it.
	lda.l $7E0372 : beq .no		; Dashing only
	lda $6A : bne .no
	lda $0E : and #$07 : beq .no
	cmp #$05 : beq .no
	cmp #$07 : beq .no
	jsr BushFunnel_PotBits : pha
	lda.l $7E02EF : lsr #4 : ora 1,s : sta 1,s
	pla : eor #$FF : and $0E : and #$07 : bne .no
	sec
	rts
.no
	clc
	rts

BushFunnel_PotBits:
; Returns A = the probe bits whose point is on a pot (indoors only).
; A pot is a manipulable tile ($70-$7F) whose object is a small
; liftable one, the same test the lift routine uses ($01DA33).
	lda $1B : bne +
	lda #$00
	rts
+
	phx
	php
	rep #$30
	pea $0000			; Result
	cpy #$0000 : bne .horizontal

	; Vertical move: points at X+0, X+8, X+15 on the row in $51
	lda $22 : ldy $51 : jsr .check : bcc +
	lda 1,s : ora #$0001 : sta 1,s
+
	lda $22 : clc : adc #$0008 : ldy $51 : jsr .check : bcc +
	lda 1,s : ora #$0002 : sta 1,s
+
	lda $22 : clc : adc #$000F : ldy $51 : jsr .check : bcc .done
	lda 1,s : ora #$0004 : sta 1,s
	bra .done

.horizontal
	; Leading column: X+0 / X+15 at probe time, X-1 / X+16 after the snap
	lda $31 : and #$0080 : bne .left
	lda $22 : clc : adc #$000F
	cpy #$0002 : bne +
	inc
+
	bra .column
.left
	lda $22
	cpy #$0002 : bne .column
	dec
.column
	pha				; Column X, result now at 3,s
	lda $20 : clc : adc #$0008 : tay : lda 1,s : jsr .check : bcc +
	lda 3,s : ora #$0001 : sta 3,s
+
	lda $20 : clc : adc #$0010 : tay : lda 1,s : jsr .check : bcc +
	lda 3,s : ora #$0002 : sta 3,s
+
	lda $20 : clc : adc #$0017 : tay : lda 1,s : jsr .check : bcc +
	lda 3,s : ora #$0004 : sta 3,s
+
	pla

.done
	pla				; Result
	plp
	plx
	rts

.check
; In: A = X, Y = Y (16-bit). Carry set when that point is on a pot.
	and $EC : lsr : lsr : lsr : and #$003F : pha	; Same masking as the tile probes ($EC)
	tya : and $EC : asl : asl : asl
	clc : adc 1,s : sta 1,s
	lda $EE : and #$00FF : beq +
	lda 1,s : ora #$1000 : sta 1,s
+
	plx
	lda.l $7F2000,x : and #$00F0 : cmp #$0070 : bne +
	lda.l $7F2000,x : and #$000F : asl : tax
	lda.l $7E0500,x : and #$F0F0 : cmp #$1010 : bne +
	sec
	rts
+
	clc
	rts
