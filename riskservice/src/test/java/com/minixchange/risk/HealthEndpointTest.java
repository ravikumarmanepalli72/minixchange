package com.minixchange.risk;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

/** The service starts without a database and answers the health check with a status field. */
@SpringBootTest
@AutoConfigureMockMvc
class HealthEndpointTest {

    @Autowired
    MockMvc mvc;

    @Test
    void healthReportsAStatus() throws Exception {
        // 200/UP with Postgres, 503/DOWN without: both are valid answers here
        mvc.perform(get("/actuator/health")).andExpect(jsonPath("$.status").exists());
    }
}
