sub Main()
    screen = CreateObject("roSGScreen")
    port = CreateObject("roMessagePort")
    screen.setMessagePort(port)
    screen.CreateScene("Wall")
    screen.show()
    ' keeps the Roku screensaver away while the wall is running
    ticker = CreateObject("roAppManager")
    while true
        msg = wait(60000, port)
        if msg = invalid
            ticker.UpdateLastKeyPressTime()
        else if type(msg) = "roSGScreenEvent" and msg.isScreenClosed()
            return
        end if
    end while
end sub

' same wall when the stick sits idle, if picked in Settings > Theme > Screensavers
sub RunScreenSaver()
    screen = CreateObject("roSGScreen")
    port = CreateObject("roMessagePort")
    screen.setMessagePort(port)
    screen.CreateScene("Wall")
    screen.show()
    while true
        msg = wait(0, port)
        if type(msg) = "roSGScreenEvent" and msg.isScreenClosed() then return
    end while
end sub
