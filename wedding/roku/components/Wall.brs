sub init()
    m.host = "https://jessi-rodo.rodolfoaamattos.workers.dev"
    m.items = []
    m.newest = invalid
    m.sig = ""
    m.queue = []
    m.jumped = false
    m.pos = 0
    m.cur = 0
    m.last = ""
    m.pending = invalid
    m.p = [m.top.findNode("p0"), m.top.findNode("p1")]
    m.fade = m.top.findNode("fade")
    m.hold = m.top.findNode("hold")
    m.stuck = m.top.findNode("stuck")
    m.p[0].observeField("loadStatus", "onLoad")
    m.p[1].observeField("loadStatus", "onLoad")
    m.hold.observeField("fire", "showNext")
    m.stuck.observeField("fire", "giveUp")
    m.feed = CreateObject("roSGNode", "Feed")
    m.feed.host = m.host
    m.feed.key = "jessiyrodo"
    m.feed.observeField("data", "onData")
    m.feed.control = "RUN"
end sub

sub onData()
    d = m.feed.data
    if d = invalid or d.items = invalid then return
    m.items = d.items
    top = 0&
    sig = ""
    for each x in d.items
        sig = sig + x.id
        at = 0&
        if x.at <> invalid then at = x.at
        if m.newest <> invalid and at > m.newest then m.queue.push(x)
        if at > top then top = at
    end for
    if m.newest = invalid or top > m.newest then m.newest = top
    if sig <> m.sig then
        m.sig = sig
        m.pos = 0
    end if
    hint = ""
    if d.hint <> invalid and d.hint <> "" then hint = d.hint
    m.top.findNode("hint").text = hint
    if m.pending = invalid and m.hold.control <> "start" then showNext()
end sub

' play the server's order (it holds the mix); photos that just arrived jump in every other turn
function pickNext() as object
    n = m.items.count()
    if n = 0 then return invalid
    if m.queue.count() > 0 and not m.jumped
        m.jumped = true
        return m.queue.shift()
    end if
    m.jumped = false
    it = m.items[m.pos mod n]
    m.pos = m.pos + 1
    if it.id = m.last and n > 1
        it = m.items[m.pos mod n]
        m.pos = m.pos + 1
    end if
    return it
end function

sub showNext()
    if m.pending <> invalid then return
    it = pickNext()
    if it = invalid
        m.p[m.cur].opacity = 0
        m.last = ""
        m.top.findNode("user").text = ""
        m.top.findNode("empty").visible = true
        m.hold.control = "stop"
        return
    end if
    if it.id = m.last
        m.hold.control = "start"
        return
    end if
    m.pending = it
    m.stuck.control = "start"
    m.p[1 - m.cur].uri = m.host + "/w/" + it.id
end sub

sub onLoad(event as object)
    if m.pending = invalid then return
    n = 1 - m.cur
    if event.getNode() <> m.p[n].id then return
    if event.getData() = "failed"
        giveUp()
    else if event.getData() = "ready"
        m.stuck.control = "stop"
        m.top.findNode("fin").fieldToInterp = m.p[n].id + ".opacity"
        m.top.findNode("fout").fieldToInterp = m.p[m.cur].id + ".opacity"
        if m.last = "" then m.p[m.cur].opacity = 0
        mode = "scaleToFit"
        if m.pending.fill = true then mode = "scaleToZoom"
        m.p[n].loadDisplayMode = mode
        m.fade.control = "start"
        m.top.findNode("empty").visible = false
        who = ""
        if m.pending.user <> "" then who = "Photo: " + m.pending.user
        m.top.findNode("user").text = who
        m.last = m.pending.id
        m.cur = n
        m.pending = invalid
        m.hold.control = "start"
    end if
end sub

sub giveUp()
    m.stuck.control = "stop"
    m.pending = invalid
    m.p[1 - m.cur].uri = ""
    m.hold.control = "start"
end sub
