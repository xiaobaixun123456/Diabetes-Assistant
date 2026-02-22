package com.itheima;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("com.itheima.consullant.mapper")
public class Consullant1Application {

    public static void main(String[] args) {
        SpringApplication.run(Consullant1Application.class, args);
    }

}
