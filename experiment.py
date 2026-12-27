"""Switch traffic between two releases."""

RULE = "The stable Service starts on blue and both releases have distinct selectors."


def contract(m):
    return m["Service/store"]["spec"]["selector"] == {"app": "blue"} and all(
        m["Deployment/" + v]["spec"]["selector"]["matchLabels"] == {"app": v}
        for v in ["blue", "green"]
    )


def regress(m):
    m["Service/store"]["spec"]["selector"]["app"] = "green"


def run(l, check):
    l.ready("deployment/blue", "deployment/green", "pod/buyer")

    def response():
        return l.inside("buyer", "wget", "-T", "3", "-qO-", "http://store/")

    l.until("Blue serves the first request", lambda: response() == "blue")
    for version in ["green", "blue"]:
        l.patch("service/store", {"spec": {"selector": {"app": version}}})
        l.until("New connections reach " + version, lambda: response() == version)
        check(
            l.obj("deployment/" + version)["status"]["readyReplicas"] == 1,
            "Selected backend is ready",
        )
