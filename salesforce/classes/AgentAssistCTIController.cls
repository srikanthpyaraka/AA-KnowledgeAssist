public with sharing class AgentAssistCTIController {

    public class SessionInitRequest {
        @AuraEnabled public String ucid { get; set; }
        @AuraEnabled public String agent_id { get; set; }
        @AuraEnabled public String ani { get; set; }
        @AuraEnabled public String dnis { get; set; }
        @AuraEnabled public Integer agent_assist_flag { get; set; }
    }

    public class SessionInitResponse {
        @AuraEnabled public String status { get; set; }
        @AuraEnabled public String conversation_id { get; set; }
        @AuraEnabled public String ticket { get; set; }
    }

    @AuraEnabled
    public static SessionInitResponse initializeSession(String ucid, String ani, String dnis) {
        SessionInitRequest req = new SessionInitRequest();
        req.ucid = ucid;
        req.agent_id = UserInfo.getUserId();
        req.ani = ani;
        req.dnis = dnis;
        req.agent_assist_flag = 1;

        Http http = new Http();
        HttpRequest request = new HttpRequest();
        request.setEndpoint('callout:ADT_Agent_Assist_API/api/v1/session/initialize');
        request.setMethod('POST');
        request.setHeader('Content-Type', 'application/json');
        request.setBody(JSON.serialize(req));

        HttpResponse response = http.send(request);

        if (response.getStatusCode() == 200) {
            return (SessionInitResponse) JSON.deserialize(response.getBody(), SessionInitResponse.class);
        } else {
            throw new AuraHandledException('Error initializing Agent Assist session: ' + response.getBody());
        }
    }
}
