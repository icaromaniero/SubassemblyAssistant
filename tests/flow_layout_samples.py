from pkt_engine.xml_index import WF, XAML

PRESENTATION = 'http://schemas.microsoft.com/netfx/2009/xaml/activities/presentation'
VIEW = 'http://schemas.microsoft.com/winfx/2006/xaml/presentation'
CHART = '/0/0'


def visual(location='20,20', size='100,30', routes=()):
    entries = ''.join(f'<av:PointCollection x:Key="{key}">{value}</av:PointCollection>'
                      for key, value in routes)
    return (f'<sap:WorkflowViewStateService.ViewState><scg:Dictionary x:TypeArguments="x:String, x:Object">'
            f'<av:Point x:Key="ShapeLocation">{location}</av:Point>'
            f'<av:Size x:Key="ShapeSize">{size}</av:Size>{entries}'
            '</scg:Dictionary></sap:WorkflowViewStateService.ViewState>')


def workflow(body, start):
    state = visual(size='60,75', routes=[('ConnectorLocation', '50,95 50,100')])
    return (f'<Activity xmlns="{WF}" xmlns:x="{XAML}" xmlns:av="{VIEW}" '
            f'xmlns:sap="{PRESENTATION}" xmlns:scg="clr-namespace:System.Collections.Generic;assembly=mscorlib">'
            f'<Flowchart StartNode="{{x:Reference {start}}}">{state}{body}</Flowchart></Activity>').encode()


def step(name, target=None, location='20,20'):
    connector = [('ConnectorLocation', '50,50 50,100')] if target else []
    edge = f' Next="{{x:Reference {target}}}"' if target else ''
    return f'<FlowStep x:Name="{name}"{edge}>{visual(location=location, routes=connector)}<WriteLine Text="[&quot;P1&quot;]" /></FlowStep>'


def progressive(count, *, spread=False):
    body = []
    for i in range(count):
        decision_location = f'{150+(i%3)*24},{130+i*55}' if spread else '20,20'
        result_location = f'{65+(i%4)*43},{145+i*55}' if spread else '20,20'
        state = visual(location=decision_location, size='70,87', routes=[
            ('TrueConnector', '20,63.5 20,100'), ('FalseConnector', '90,63.5 90,100')])
        false = f'D{i+1}' if i+1 < count else 'Fallback'
        body.append(f'<FlowDecision x:Name="D{i}" Condition="[Query{i}]" '
                    f'True="{{x:Reference Hit{i}}}">{state}'
                    f'<FlowDecision.False><x:Reference Name="{false}"/></FlowDecision.False></FlowDecision>')
        body.append(step(f'Hit{i}', 'Join', result_location))
    fallback = f'190,{180+count*55}' if spread else '20,20'
    convergence = f'155,{245+count*55}' if spread else '20,20'
    return workflow(''.join(body)+step('Fallback', 'Join', fallback)+step('Join', location=convergence), 'D0')
