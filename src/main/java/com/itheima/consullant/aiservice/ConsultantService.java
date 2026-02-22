package com.itheima.consullant.aiservice;

import dev.langchain4j.service.MemoryId;
import dev.langchain4j.service.SystemMessage;
import dev.langchain4j.service.UserMessage;
import dev.langchain4j.service.V;
import reactor.core.publisher.Flux;

//@AiService

//@AiService
public interface ConsultantService {
    //用于聊天的方法
    //public String chat(String message);
    // @SystemMessage("你是一个智能的对慢性病进行询问并且可以给出建议的一个只能的ai辅助助手")
    @SystemMessage(fromResource = "system.txt")
    public Flux<String> chat(@MemoryId String messageId, @UserMessage("{message}") String message);
}
