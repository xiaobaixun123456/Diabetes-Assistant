package com.itheima.consullant.controller;

import com.itheima.consullant.aiservice.ConsultantService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Flux;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferFactory;

@RestController
public class ChatController {
    @Autowired
    private ConsultantService consultantService;

    @GetMapping("/chat")
    public Flux<DataBuffer> chat(@RequestParam String memoryId, @RequestParam String message, ServerWebExchange exchange) {
        // 设置响应头
        ServerHttpResponse response = exchange.getResponse();
        response.getHeaders().set("Content-Type", MediaType.TEXT_PLAIN_VALUE + ";charset=utf-8");
        response.getHeaders().add("Cache-Control", "no-cache");
        response.getHeaders().add("Connection", "keep-alive");
        
        final DataBufferFactory dataBufferFactory = response.bufferFactory();
        
        // 使用Flux.create将整个调用包装在异步线程中
        return Flux.create(sink -> {
            // 在boundedElastic线程池中执行
            reactor.core.scheduler.Schedulers.boundedElastic().schedule(() -> {
                try {
                    // 订阅consultantService.chat的结果
                    consultantService.chat(memoryId, message)
                            .subscribe(
                                    content -> {
                                        try {
                                            // 创建DataBuffer，确保UTF-8编码
                                            DataBuffer buffer = dataBufferFactory.wrap(content.getBytes("UTF-8"));
                                            sink.next(buffer);
                                        } catch (Exception e) {
                                            sink.error(e);
                                        }
                                    },
                                    sink::error,
                                    sink::complete
                            );
                } catch (Exception e) {
                    sink.error(e);
                }
            });
        });
    }
    /*@RequestMapping("/chat")
    public String chat(String message){
        String result = consultantService.chat(message);
       return result;
    }*/

//    @Autowired
//    private OpenAiChatModel model;
//    @RequestMapping("/chat")
//    public String chat(String message){//浏览器传递的用户问题
//        String result =model.chat(message);
//        return result;
//    }

}
