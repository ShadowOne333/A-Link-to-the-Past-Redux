;****************************************************************
;	Bully and Ball Guy (sprite $B9, Dark World) act like normal NPCs
;
; 1. Talk on an A press, from nearby.
;    In vanilla these two start their dialogue as soon as Link touches
;    them (Sprite_ShowMessageFromPlayerContact, $05E1F0). Here they talk
;    when A is pressed with Link within 16 px of them (touching, or a
;    pixel or two off: walking into them stops Link ~14 px away) and not
;    facing away. No exact facing needed (they move a lot, and the Ball
;    Guy hops), so talking works while being shoved too.
;    No talk cooldown: vanilla skips the talk check for 64 frames after
;    a message ($0F10,X) so touching them does not re-trigger it at once;
;    with an A press that is not needed, so they can be talked to again
;    right away.
;    No back-off: talking no longer makes them reverse direction (the
;    bounce of the old touch-to-talk); they carry on with what they were
;    doing.
;
; 2. Solid to Link, and they slide him out of their way.
;    In vanilla Link walks straight through them. Now, every frame Link
;    overlaps one of them, a 2 px/frame drag is added to $0B7C/$0B7E
;    (X/Y), the drag conveyor-type sprites use. Link's movement code
;    adds it before tile collision, so walls and stones always win:
;    Link can never be shoved into or through them.
;     - The drag is on ONE axis per frame (a diagonal drag into a wall
;       corner is cancelled whole by the collision code).
;     - Link walking into them: held at their edge the way other NPCs
;       do it (put back where he stood before his step, $0FC2/$0FC4;
;       a dash stops). No push, so no push/pull flicker shaking the
;       camera. Only used when he was clear before the step, so it can
;       never hold him inside them.
;     - They move into Link: pushed straight away from them, 1 px when
;       only 1 px in (matches their pace, a smooth slide), else 2 px.
;     - Overlap is its own box check, every frame (the vanilla contact
;       check $06F129 only tests each sprite 1 frame in 4).
;     - Deep inside (pinned against a wall, the straight push blocked):
;       every 8 frames the drag cycles away / sideways + / away /
;       sideways -, so whichever way is open gets him out.
;    The vanilla Sprite_PlayerCantPassThrough ($1EF4F3) is not used: it
;    puts Link back even when he was already inside, which held him there.
;****************************************************************

; Ball Guy talk call (messages $015B / $015C)
org $1EEDFD	; 0x0F6DFD
	jsl BullyTalk_TalkThenShove	; Originally JSL $85E1F0

; Bully talk call (messages $015D / $015E)
org $1EEE3A	; 0x0F6E3A
	jsl BullyTalk_TalkThenShove	; Originally JSL $85E1F0

; Ball Guy talk subroutine head
; Originally LDA $0F10,X : BNE $1EEE20 : LDA $7EF357 (BD 10 0F D0 33 AF 57 F3 7E)
org $1EEDE8	; 0x0F6DE8
	jsl BullyTalk_NoCooldown
	db $D0,$32		; BNE $1EEE20: never taken (the hook returns Z set)
	nop #3			; Falls into the vanilla AND #$01 at $1EEDF1

; Bully talk subroutine head
; Originally LDA $0F10,X : BNE $1EEE55 : LDA $7EF357 (BD 10 0F D0 2B AF 57 F3 7E)
org $1EEE25	; 0x0F6E25
	jsl BullyTalk_NoCooldown
	db $D0,$2A		; BNE $1EEE55: never taken (the hook returns Z set)
	nop #3			; Falls into the vanilla AND #$01 at $1EEE2E

; Free space in the expanded ROM (bank $3D: beam_scaling.asm uses $3D8000-$3D8016)
%fseek($3D8040)		; 0x1E8040
BullyTalk_NoCooldown:
; Replaces the vanilla talk cooldown check (LDA $0F10,X : BNE skip), so the
; talk check (and the shove after it) runs every active frame.
; Out: A = $7EF357 (Moon Pearl), Z set (the BNE after the hook is never taken).
	lda.l $7EF357
	sep #$02
	rtl

BullyTalk_TalkThenShove:
; In: A/Y = message, X = sprite slot.
; Out: carry always clear. On carry set the vanilla callers make the NPC back
; off (velocities reversed; the Ball Guy may also run $1EEDC2) and restart
; the talk cooldown: the bounce of the old touch-to-talk. The message itself
; is already started here, so they just carry on with what they were doing.
	jsl BullyTalk_Talk
	jsl BullyTalk_Shove
	clc
	rtl

;----------------------------------------
BullyTalk_Talk:
; In: A/Y = message, X = sprite slot. Out: carry set if the message was started.
; Uses $00-$07.
	sta $1CF0 : sty $1CF1
	lda $F6 : bpl .no		; A not newly pressed
	jsl $07F4D0|$800000	; Link busy (recoil, carrying, receiving an item...)? carry set if so
	bcs .no
	jsr BullyTalk_Deltas	; $00 = dx, $02 = dy (16-bit, Link minus NPC)
	rep #$20
	lda $00 : clc : adc.w #16 : cmp.w #33 : bcs .no16	; |dx| <= 16
	lda $02 : clc : adc.w #16 : cmp.w #33 : bcs .no16	; |dy| <= 16
	sep #$20
	lda $2F			; Link's facing: not away from the NPC
	beq .up
	cmp #$02 : beq .down
	cmp #$04 : beq .left
.right	; Facing right: NPC not on Link's left (dx <= 4)
	rep #$20 : lda $00 : bmi .yes16 : cmp.w #5 : bcc .yes16 : bra .no16
.left	; Facing left: NPC not on Link's right (dx >= -4)
	rep #$20 : lda $00 : bpl .yes16 : cmp.w #$FFFC : bcs .yes16 : bra .no16
.down	; Facing down: NPC not above Link (dy <= 4)
	rep #$20 : lda $02 : bmi .yes16 : cmp.w #5 : bcc .yes16 : bra .no16
.up	; Facing up: NPC not below Link (dy >= -4)
	rep #$20 : lda $02 : bpl .yes16 : cmp.w #$FFFC : bcs .yes16
.no16
	sep #$20
.no
	clc
	rtl
.yes16
	sep #$20
	lda $1CF0 : ldy $1CF1
	jsl $05E219|$800000	; Sprite_ShowMessageUnconditional (keeps X)
	sec
	rtl

BullyTalk_Deltas:
; In: X = sprite slot. Out (16-bit): $00 = Link X - sprite X, $02 = Link Y + 8 - sprite Y
; (the centers line up at 0,0, as in Sprite_DirectionToFaceLink).
; Uses $04-$0B. 8-bit A on entry and exit.
	rep #$20
	lda $22 : sta $08 : lda $20 : sta $0A	; Link now
	bra BullyTalk_DeltasFrom
BullyTalk_DeltasPrev:
; As BullyTalk_Deltas, for where Link stood before this frame's step
; ($0FC2/$0FC4, saved at the top of Link's main routine, $078007).
	rep #$20
	lda $0FC2 : sta $08 : lda $0FC4 : sta $0A
BullyTalk_DeltasFrom:
	sep #$20
	lda $0D10,x : sta $04 : lda $0D30,x : sta $05
	lda $0D00,x : sta $06 : lda $0D20,x : sta $07
	rep #$20
	lda $08 : sec : sbc $04 : sta $00
	lda $0A : clc : adc.w #$0008 : sec : sbc $06 : sta $02
	sep #$20
	rts

;----------------------------------------
BullyTalk_Shove:
; In: X = sprite slot (8-bit A/X/Y). Keeps X; A/Y and $00-$0C are clobbered.
; Overlap box: |dx| < 14 and |dy| < 14 (both bodies ~16 px). Checked every
; frame (the vanilla contact check $06F129 only tests 1 frame in 4).
	lda $5D
	cmp #$13 : beq .skip	; Hookshot: no shove (same exception as conveyors)
	cmp #$03 : bne .go	; Spin attack: no shove
.skip
	rtl
.go
	jsr BullyTalk_DeltasPrev	; Was Link already overlapping before his step?
	jsr BullyTalk_Overlap
	lda #$00 : rol : sta $0C	; $0C = 1 if he was clear (he walked in)
	jsr BullyTalk_Deltas	; $00 = dx, $02 = dy (16-bit, Link minus NPC)
	jsr BullyTalk_Overlap	; $04 = |dx|, $06 = |dy|
	bcs .done
	lda $0C : beq .inside

; Link walked into the NPC: hold him at its edge like other NPCs do
; (Sprite_PlayerCantPassThrough's $1EF508): put him back where he stood
; before his step (a spot that was clear, so never inside a wall) and stop
; a dash. Steady, no push/pull flicker shaking the camera.
	phx
	jsl $0FF540|$800000	; Link back to $0FC2/$0FC4
	stz $5E
	jsl $0791B9|$800000	; Stop a Pegasus Boots dash
	plx
	rtl

; Link was already inside (the NPC moved into him): push him out
.inside
	rep #$20
	lda $06 : cmp $04
	sep #$20
	bcs .vertical		; |dy| >= |dx|: push up/down

; Push left/right: Y = 0 right (Link right of the NPC), 1 left
	ldy #$00 : lda $01 : bpl + : iny : +
	lda $04 : bra .depth

; Push down/up: Y = 2 down (Link below the NPC), 3 up
.vertical
	ldy #$02 : lda $03 : bpl + : iny : +
	lda $06
.depth
	cmp #13 : beq .light	; Only 1 px in: 1 px push, to match their pace smoothly
	cmp #$08 : bcs .push	; Shallow: straight away
	lda $1A : and #$08 : beq .push		; Deep: away on even phases...
	cpy #$02 : bcs +
	ldy #$02 : bra .sideways		; ...else slide along the other axis
+	ldy #$00
.sideways
	lda $1A : and #$10 : beq .push	; Every other sideways phase, the other way
	iny			; 0 right -> 1 left, 2 down -> 3 up
.push
	phx
	tya : asl : tax
	rep #$20
	lda.l .drag_x,x : clc : adc $0B7C : sta $0B7C
	lda.l .drag_y,x : clc : adc $0B7E : sta $0B7E
	sep #$20
	plx
.done
	rtl
.light
	phx
	tya : asl : tax
	rep #$20
	lda.l .light_x,x : clc : adc $0B7C : sta $0B7C
	lda.l .light_y,x : clc : adc $0B7E : sta $0B7E
	sep #$20
	plx
	rtl

.drag_x		dw $0002,$FFFE,$0000,$0000	; Right, left, down, up
.drag_y		dw $0000,$0000,$0002,$FFFE
.light_x	dw $0001,$FFFF,$0000,$0000
.light_y	dw $0000,$0000,$0001,$FFFF

BullyTalk_Overlap:
; In: $00/$02 = dx/dy (16-bit). Out: carry clear if overlapping (|dx| < 14 and
; |dy| < 14), $04 = |dx|, $06 = |dy|. 8-bit A on entry and exit.
	rep #$20
	lda $00 : bpl + : eor.w #$FFFF : inc : +
	sta $04
	lda $02 : bpl + : eor.w #$FFFF : inc : +
	sta $06
	lda $04 : cmp.w #14 : bcs .out
	lda $06 : cmp.w #14
.out
	sep #$20
	rts
