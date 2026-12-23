sub init()
    m.top.functionName = "poll"
end sub

sub poll()
    while true
        x = CreateObject("roUrlTransfer")
        x.SetCertificatesFile("common:/certs/ca-bundle.crt")
        x.InitClientCertificates()
        x.SetUrl(m.top.host + "/api/wall?k=" + m.top.key)
        port = CreateObject("roMessagePort")
        x.SetMessagePort(port)
        if x.AsyncGetToString()
            msg = wait(20000, port)
            if type(msg) = "roUrlEvent" and msg.GetResponseCode() = 200
                d = ParseJson(msg.GetString())
                if d <> invalid then m.top.data = d
            else if msg = invalid
                x.AsyncCancel()
            end if
        end if
        sleep(30000)
    end while
end sub
